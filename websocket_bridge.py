"""
WebSocket Bridge Server for KAIRA React Frontend
Connects React app to ZMQ backend services
"""

import asyncio
import json
import logging
import zmq
import zmq.asyncio
from aiohttp import web
import aiohttp
import sys

# Fix for Windows: ZMQ requires WindowsSelectorEventLoopPolicy
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WebSocketBridge:
    def __init__(self):
        self.app = web.Application()
        self.app.router.add_get('/ws', self.websocket_handler)
        self.app.router.add_get('/health', self.health_check)

        # Store connected WebSocket clients
        self.clients = set()

        # ZMQ context
        self.zmq_context = zmq.asyncio.Context()

        # ZMQ subscribers
        self.liveapi_sub = None  # Port 5556 - AI responses
        self.face_sub = None     # Port 5558 - Face recognition
        self.ui_state_sub = None # Port 5559 - UI state updates from headless mode

        # State tracking
        self.current_state = {
            'status': 'idle',  # idle, listening, thinking, speaking
            'user_text': '',
            'ai_text': '',
            'audio_amplitude': 0.0,
            'expression': 'neutral',
            'identity': None
        }

    async def health_check(self, request):
        """Health check endpoint"""
        return web.json_response({'status': 'ok', 'clients': len(self.clients)})

    async def websocket_handler(self, request):
        """Handle WebSocket connections from React frontend"""
        ws = web.WebSocketResponse()
        await ws.prepare(request)

        self.clients.add(ws)
        logger.info(f"New WebSocket client connected. Total clients: {len(self.clients)}")

        # Send initial state
        await ws.send_json(self.current_state)

        try:
            async for msg in ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                        await self.handle_client_message(data, ws)
                    except json.JSONDecodeError:
                        logger.error(f"Invalid JSON from client: {msg.data}")
                elif msg.type == aiohttp.WSMsgType.ERROR:
                    logger.error(f"WebSocket error: {ws.exception()}")
        finally:
            self.clients.discard(ws)
            logger.info(f"WebSocket client disconnected. Total clients: {len(self.clients)}")

        return ws

    async def handle_client_message(self, data, ws):
        """Handle messages from React frontend"""
        msg_type = data.get('type')

        if msg_type == 'ping':
            await ws.send_json({'type': 'pong'})
        elif msg_type == 'get_state':
            await ws.send_json(self.current_state)
        else:
            logger.warning(f"Unknown message type from client: {msg_type}")

    async def broadcast_to_clients(self, message):
        """Broadcast message to all connected WebSocket clients"""
        if not self.clients:
            return

        # Remove disconnected clients
        disconnected = set()
        for ws in self.clients:
            try:
                await ws.send_json(message)
            except Exception as e:
                logger.error(f"Error sending to client: {e}")
                disconnected.add(ws)

        self.clients -= disconnected

    async def zmq_liveapi_listener(self):
        """Listen to LiveAPI ZMQ messages (port 5556)"""
        self.liveapi_sub = self.zmq_context.socket(zmq.SUB)
        self.liveapi_sub.connect("tcp://127.0.0.1:5556")
        self.liveapi_sub.setsockopt_string(zmq.SUBSCRIBE, "")

        logger.info("Connected to LiveAPI ZMQ (port 5556)")

        while True:
            try:
                # Receive multipart message (topic, payload)
                parts = await self.liveapi_sub.recv_multipart()
                if len(parts) >= 2:
                    topic = parts[0].decode()
                    payload = json.loads(parts[1].decode())
                    await self.process_liveapi_message(payload)
                else:
                    logger.warning(f"Unexpected message format from LiveAPI: {parts}")
            except Exception as e:
                logger.error(f"Error in LiveAPI listener: {e}")
                await asyncio.sleep(1)

    async def process_liveapi_message(self, message):
        """Process messages from LiveAPI"""
        msg_type = message.get('type')

        if msg_type == 'user_transcript':
            self.current_state['user_text'] = message.get('text', '')
            self.current_state['status'] = 'thinking'
            await self.broadcast_to_clients({
                'type': 'user_transcript',
                'text': self.current_state['user_text'],
                'status': 'thinking'
            })

        elif msg_type == 'ai_response':
            self.current_state['ai_text'] = message.get('text', '')
            self.current_state['status'] = 'speaking'
            await self.broadcast_to_clients({
                'type': 'ai_response',
                'text': self.current_state['ai_text'],
                'status': 'speaking'
            })

        elif msg_type == 'audio_amplitude':
            amplitude = message.get('amplitude', 0.0)
            self.current_state['audio_amplitude'] = amplitude
            await self.broadcast_to_clients({
                'type': 'audio_amplitude',
                'amplitude': amplitude
            })

        elif msg_type == 'status':
            status = message.get('status', 'idle')
            self.current_state['status'] = status
            await self.broadcast_to_clients({
                'type': 'status',
                'status': status
            })

        elif msg_type == 'listening':
            self.current_state['status'] = 'listening'
            await self.broadcast_to_clients({
                'type': 'status',
                'status': 'listening'
            })

    async def zmq_face_listener(self):
        """Listen to Face Recognition ZMQ messages (port 5558)"""
        self.face_sub = self.zmq_context.socket(zmq.SUB)
        self.face_sub.connect("tcp://127.0.0.1:5558")
        self.face_sub.setsockopt_string(zmq.SUBSCRIBE, "")

        logger.info("Connected to Face Recognition ZMQ (port 5558)")

        while True:
            try:
                # Receive multipart message
                parts = await self.face_sub.recv_multipart()
                if len(parts) == 1:
                    # Single part - direct JSON
                    payload = json.loads(parts[0].decode())
                elif len(parts) >= 2:
                    # Multipart - topic + payload
                    payload = json.loads(parts[1].decode())
                else:
                    logger.warning(f"Unexpected message format from Face Recognition: {parts}")
                    continue

                await self.process_face_message(payload)
            except Exception as e:
                logger.error(f"Error in Face listener: {e}")
                await asyncio.sleep(1)

    async def process_face_message(self, message):
        """Process messages from Face Recognition"""
        identity = message.get('identity')
        if identity:
            self.current_state['identity'] = identity
            await self.broadcast_to_clients({
                'type': 'identity',
                'identity': identity
            })

    async def zmq_ui_state_listener(self):
        """Listen to UI State ZMQ messages from headless mode (port 5559)"""
        self.ui_state_sub = self.zmq_context.socket(zmq.SUB)
        self.ui_state_sub.connect("tcp://127.0.0.1:5559")
        self.ui_state_sub.setsockopt_string(zmq.SUBSCRIBE, "")

        logger.info("Connected to UI State ZMQ (port 5559)")

        while True:
            try:
                message = await self.ui_state_sub.recv_json()
                msg_type = message.get('type')

                logger.info(f"Received from ZMQ 5559: {msg_type} - {message}")

                # Forward all UI state messages to WebSocket clients
                if msg_type in ['user_transcript', 'ai_response', 'audio_amplitude', 'status']:
                    # Update local state
                    if msg_type == 'user_transcript':
                        self.current_state['user_text'] = message.get('text', '')
                    elif msg_type == 'ai_response':
                        self.current_state['ai_text'] = message.get('text', '')
                    elif msg_type == 'audio_amplitude':
                        self.current_state['audio_amplitude'] = message.get('amplitude', 0.0)
                    elif msg_type == 'status':
                        self.current_state['status'] = message.get('status', 'idle')

                    # Broadcast to all WebSocket clients
                    logger.info(f"Broadcasting to {len(self.clients)} WebSocket clients")
                    await self.broadcast_to_clients(message)

            except Exception as e:
                logger.error(f"Error in UI State listener: {e}")
                await asyncio.sleep(1)

    async def start_background_tasks(self, app):
        """Start background ZMQ listeners"""
        app['liveapi_listener'] = asyncio.create_task(self.zmq_liveapi_listener())
        app['face_listener'] = asyncio.create_task(self.zmq_face_listener())
        app['ui_state_listener'] = asyncio.create_task(self.zmq_ui_state_listener())
        logger.info("Background tasks started")

    async def cleanup_background_tasks(self, app):
        """Cleanup background tasks"""
        for task_name in ['liveapi_listener', 'face_listener', 'ui_state_listener']:
            if task_name in app:
                app[task_name].cancel()
                try:
                    await app[task_name]
                except asyncio.CancelledError:
                    pass

        if self.liveapi_sub:
            self.liveapi_sub.close()
        if self.face_sub:
            self.face_sub.close()
        if self.ui_state_sub:
            self.ui_state_sub.close()

        self.zmq_context.term()
        logger.info("Background tasks cleaned up")

    def run(self, host='0.0.0.0', port=8082):
        """Run the WebSocket bridge server"""
        self.app.on_startup.append(self.start_background_tasks)
        self.app.on_cleanup.append(self.cleanup_background_tasks)

        logger.info(f"Starting WebSocket Bridge on {host}:{port}")
        web.run_app(self.app, host=host, port=port)


if __name__ == '__main__':
    bridge = WebSocketBridge()
    bridge.run()
