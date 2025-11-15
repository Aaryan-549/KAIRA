import asyncio
import json
import cv2
import numpy as np
from aiohttp import web
from aiortc import RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from av import VideoFrame
import threading
import queue
import traceback
import time

# ============================================================================
# SINGLETON SHARED CAMERA - Opened once, shared across all WebRTC connections
# ============================================================================
class SharedCameraCapture:
    """Singleton that holds a persistent camera capture and frame queue."""
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, camera_index=0):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, camera_index=0):
        if self._initialized:
            return
        
        self.camera_index = camera_index
        self.cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)  # ✅ Windows: Use DirectShow
        
        if not self.cap.isOpened():
            raise Exception(f"Could not open video capture device {self.camera_index}")
        
        # Set camera properties
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_FPS, 30)

        self.q = queue.Queue(maxsize=2)  # Small buffer for latest frames
        self.running = True
        self.ref_count = 0  # Track how many tracks are using this camera
        self.ref_lock = threading.Lock()

        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()
        print(f"✅ SHARED Camera {self.camera_index} initialized (singleton)")
        self._initialized = True

    def acquire(self):
        """Increment reference count when a track starts using the camera."""
        with self.ref_lock:
            self.ref_count += 1
            print(f"📸 Camera acquired (refs: {self.ref_count})")

    def release(self):
        """Decrement reference count when a track stops using the camera."""
        with self.ref_lock:
            self.ref_count -= 1
            print(f"📸 Camera released (refs: {self.ref_count})")
            return self.ref_count

    def get_frame_queue(self):
        """Return the shared queue for getting frames."""
        return self.q

    def _reader(self):
        """Continuously reads frames from the camera in a separate thread."""
        consecutive_failures = 0
        max_failures = 10
        
        try:
            while self.running:
                try:
                    ret, frame = self.cap.read()
                except cv2.error as e:
                    # Catch OpenCV C++ exceptions to prevent thread crash
                    consecutive_failures += 1
                    print(f"⚠️  Camera {self.camera_index} read raised OpenCV error ({consecutive_failures}/{max_failures}): {e}")
                    if consecutive_failures >= max_failures:
                        print(f"❌ Camera {self.camera_index} raised errors too many times. Stopping reader.")
                        break
                    time.sleep(0.1)
                    continue
                except Exception as e:
                    consecutive_failures += 1
                    print(f"⚠️  Camera {self.camera_index} unexpected read error ({consecutive_failures}/{max_failures}): {e}")
                    print(traceback.format_exc())
                    if consecutive_failures >= max_failures:
                        print(f"❌ Camera {self.camera_index} failed too many times. Stopping.")
                        break
                    time.sleep(0.1)
                    continue
                
                if not ret or frame is None:
                    consecutive_failures += 1
                    print(f"⚠️  Camera {self.camera_index} read failed ({consecutive_failures}/{max_failures})")
                    
                    if consecutive_failures >= max_failures:
                        print(f"❌ Camera {self.camera_index} failed too many times. Stopping.")
                        break
                        
                    # Wait a bit before retrying
                    time.sleep(0.1)
                    continue
                
                # Reset failure counter on success
                consecutive_failures = 0
                
                # Clear old frame if queue is full
                while self.q.qsize() >= self.q.maxsize:
                    try:
                        self.q.get_nowait()
                    except queue.Empty:
                        break
                
                # Put the new frame
                try:
                    self.q.put(frame, block=False)
                except queue.Full:
                    pass  # Skip frame if queue is full
        
        except Exception as e:
            # Catch-all to ensure thread doesn't crash silently
            print(f"❌ Exception in camera reader thread: {e}")
            print(traceback.format_exc())
        finally:
            # Signal that the thread is stopping
            try:
                self.q.put(None)
            except Exception:
                pass
            print(f"🛑 Camera {self.camera_index} reader thread stopped")

    def stop(self):
        """Stop the camera capture (called on final release)."""
        if self.running:
            print(f"🛑 Stopping SHARED camera {self.camera_index}...")
            self.running = False
            if self.cap.isOpened():
                self.cap.release()
            if self.thread.is_alive():
                self.thread.join(timeout=2.0)
            print(f"✅ SHARED Camera {self.camera_index} stopped")


class WebcamTrack(VideoStreamTrack):
    """Video stream track that reads from SHARED singleton camera."""
    
    def __init__(self):
        super().__init__()
        # Get or create the shared camera singleton
        self.shared_camera = SharedCameraCapture(camera_index=1)  # Updated to Logitech webcam
        self.shared_camera.acquire()
        print(f"✅ WebcamTrack created (using shared camera)")

    async def recv(self):
        """Receive the next frame from the shared camera."""
        pts, time_base = await self.next_timestamp()
        
        # Get the latest frame from the shared queue
        try:
            frame = await asyncio.wait_for(
                asyncio.to_thread(self.shared_camera.get_frame_queue().get), 
                timeout=5.0
            )
        except asyncio.TimeoutError:
            print(f"⚠️  Timeout waiting for frame from shared camera")
            frame = None

        if frame is None:
            # Reader thread has stopped or timeout occurred, return black frame
            frame = np.zeros((480, 640, 3), dtype=np.uint8)

        # Convert to VideoFrame
        frame_av = VideoFrame.from_ndarray(frame, format="bgr24")
        frame_av.pts = pts
        frame_av.time_base = time_base
        return frame_av

    def stop(self):
        """Release reference to shared camera when track stops."""
        print(f"🛑 Stopping WebcamTrack...")
        ref_count = self.shared_camera.release()
        if ref_count <= 0:
            print(f"✅ No more tracks using camera, stopping shared camera")
            self.shared_camera.stop()
        print(f"✅ WebcamTrack stopped")

    def __del__(self):
        self.stop()


# Global set to track peer connections
pcs = set()

async def offer(request):
    """Handle WebRTC offer from client."""
    try:
        params = await request.json()
        offer = RTCSessionDescription(sdp=params["sdp"], type=params["type"])
        print("📨 Received WebRTC offer")

        pc = RTCPeerConnection()
        pcs.add(pc)

        @pc.on("iceconnectionstatechange")
        async def on_iceconnectionstatechange():
            print(f"🔗 ICE connection state: {pc.iceConnectionState}")
            if pc.iceConnectionState == "failed" or pc.iceConnectionState == "closed":
                await pc.close()
                pcs.discard(pc)
                print("🔌 Peer connection closed")

        # First, set the remote description to understand what the client wants
        await pc.setRemoteDescription(offer)

        # Add SINGLE shared webcam track (reuses persistent camera)
        try:
            webcam_track = WebcamTrack()
            pc.addTrack(webcam_track)
            print("✅ Added shared camera track to peer connection")
        except Exception as e:
            print(f"❌ Failed to initialize camera: {e}")
            print(traceback.format_exc())
            return web.Response(
                status=500,
                content_type="application/json",
                text=json.dumps({"error": f"Camera initialization failed: {str(e)}"})
            )

        # Fix transceiver directions before creating answer
        # This handles cases where the client's offer doesn't properly set directions
        for transceiver in pc.getTransceivers():
            if transceiver.sender and transceiver.sender.track:
                # Ensure the transceiver has a valid direction
                if transceiver._offerDirection is None:
                    transceiver._offerDirection = "recvonly"  # Client wants to receive only
                if transceiver.direction is None:
                    transceiver.direction = "sendonly"  # We're sending only

        # Now create and set the answer
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)

        print("✅ Sending WebRTC answer")
        return web.Response(
            content_type="application/json",
            text=json.dumps(
                {"sdp": pc.localDescription.sdp, "type": pc.localDescription.type}
            ),
        )
        
    except Exception as e:
        print(f"❌ Error handling offer: {e}")
        print(traceback.format_exc())
        return web.Response(
            status=500,
            content_type="application/json",
            text=json.dumps({"error": str(e)})
        )

async def on_shutdown(app):
    """Clean up resources on shutdown."""
    print("🛑 Shutting down server...")
    coros = [pc.close() for pc in list(pcs)]
    await asyncio.gather(*coros, return_exceptions=True)
    pcs.clear()
    print("✅ All peer connections closed")

def handle_async_exception(loop, context):
    """Handle async exceptions gracefully."""
    exception = context.get("exception")
    
    if isinstance(exception, asyncio.exceptions.InvalidStateError):
        # This is a known harmless race condition in aioice
        pass
    else:
        message = context.get("message", "Unknown error")
        print(f"⚠️  Async exception: {message}")
        if exception:
            print(f"   Exception type: {type(exception).__name__}: {exception}")

if __name__ == "__main__":
    # Create application
    app = web.Application()
    app.on_shutdown.append(on_shutdown)
    app.router.add_post("/offer", offer)
    
    # Set up custom exception handler
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.set_exception_handler(handle_async_exception)
    
    print("=" * 60)
    print("🎥 CAMERA SERVER (Windows)")
    print("=" * 60)
    print("📡 Serving SINGLE SHARED camera (index 0)")
    print("    Camera opens once, shared across all WebRTC connections")
    print("    No more stuttering from open/close cycles!")
    print("🌐 Listening on http://0.0.0.0:8081")
    print("🔌 WebRTC endpoint: POST /offer")
    print("=" * 60)
    print("Press Ctrl+C to stop")
    print()
    
    try:
        web.run_app(app, host="0.0.0.0", port=8081, loop=loop)
    except KeyboardInterrupt:
        print("\n⚡ Server interrupted by user")
    finally:
        print("✅ Server shutdown complete")