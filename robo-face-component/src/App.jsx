import { useEffect, useState, useRef } from "react";
import RobotFace from "./Face";
import "./App.css";

const WEBSOCKET_URL = "ws://localhost:8082/ws";

const App = () => {
  const [expression, setExpression] = useState("neutral");
  const [mouthValue, setMouthValue] = useState(0);
  const [pupilX, setPupilX] = useState(0);
  const [pupilY, setPupilY] = useState(0);

  // KAIRA state
  const [status, setStatus] = useState("idle"); // idle, listening, thinking, speaking
  const [userText, setUserText] = useState("");
  const [aiText, setAiText] = useState("");
  const [isConnected, setIsConnected] = useState(false);
  const [audioAmplitude, setAudioAmplitude] = useState(0);
  const [conversationHistory, setConversationHistory] = useState([]); // NEW: Chat history [{role: 'user'/'assistant', text: '...'}]
  const [conversationActive, setConversationActive] = useState(false); // NEW: Is conversation mode active

  const ws = useRef(null);
  const reconnectTimeout = useRef(null);
  const wakeWordAudio = useRef(null);
  const previousStatus = useRef("idle"); // Track previous status to prevent duplicate sounds
  const chatContainerRef = useRef(null); // NEW: Auto-scroll to latest message

  // WebSocket connection
  useEffect(() => {
    const connect = () => {
      console.log("Connecting to WebSocket:", WEBSOCKET_URL);

      ws.current = new WebSocket(WEBSOCKET_URL);

      ws.current.onopen = () => {
        console.log("WebSocket connected");
        setIsConnected(true);
      };

      ws.current.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          handleWebSocketMessage(data);
        } catch (error) {
          console.error("Error parsing WebSocket message:", error);
        }
      };

      ws.current.onerror = (error) => {
        console.error("WebSocket error:", error);
      };

      ws.current.onclose = () => {
        console.log("WebSocket disconnected");
        setIsConnected(false);

        // Reconnect after 2 seconds
        reconnectTimeout.current = setTimeout(() => {
          connect();
        }, 2000);
      };
    };

    connect();

    return () => {
      if (reconnectTimeout.current) {
        clearTimeout(reconnectTimeout.current);
      }
      if (ws.current) {
        ws.current.close();
      }
    };
  }, []);

  const handleWebSocketMessage = (data) => {
    console.log("WebSocket message:", data);

    switch (data.type) {
      case "user_transcript":
        setUserText(data.text || "");
        // NEW: Add to conversation history when final (but don't clear current text yet)
        if (data.is_final && data.text) {
          setConversationHistory((prev) => {
            // Avoid duplicates
            const lastMsg = prev[prev.length - 1];
            if (lastMsg && lastMsg.role === "user" && lastMsg.text === data.text) {
              return prev;
            }
            return [...prev, { role: "user", text: data.text }];
          });
        }
        break;

      case "ai_response":
        setAiText(data.text || "");
        // NEW: Add to conversation history when final (but don't clear current text yet)
        if (data.is_final && data.text) {
          setConversationHistory((prev) => {
            // Avoid duplicates
            const lastMsg = prev[prev.length - 1];
            if (lastMsg && lastMsg.role === "assistant" && lastMsg.text === data.text) {
              return prev;
            }
            return [...prev, { role: "assistant", text: data.text }];
          });
          // Clear AI text after adding to history and a small delay
          setTimeout(() => setAiText(""), 100);
        }
        break;

      case "audio_amplitude":
        setAudioAmplitude(data.amplitude || 0);
        break;

      case "status":
        setStatus(data.status || "idle");
        break;

      case "conversation_active":
        setConversationActive(data.active || false);
        // Clear history when conversation ends
        if (!data.active) {
          setConversationHistory([]);
          setUserText("");
          setAiText("");
        }
        break;

      case "identity":
        console.log("Identity detected:", data.identity);
        break;

      default:
        console.log("Unknown message type:", data.type);
    }
  };

  // Initialize wake word audio
  useEffect(() => {
    // Create a simple beep sound using Web Audio API
    const audioContext = new (window.AudioContext || window.webkitAudioContext)();

    const playWakeWordSound = () => {
      const oscillator = audioContext.createOscillator();
      const gainNode = audioContext.createGain();

      oscillator.connect(gainNode);
      gainNode.connect(audioContext.destination);

      oscillator.frequency.value = 800; // Frequency in Hz
      oscillator.type = 'sine';

      gainNode.gain.setValueAtTime(0.3, audioContext.currentTime);
      gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.2);

      oscillator.start(audioContext.currentTime);
      oscillator.stop(audioContext.currentTime + 0.2);
    };

    wakeWordAudio.current = playWakeWordSound;
  }, []);

  // Update expression based on status
  useEffect(() => {
    // Only play wake word sound when transitioning TO "listening" from "idle" (not from thinking/speaking)
    if (status === "listening" && previousStatus.current === "idle") {
      if (wakeWordAudio.current) {
        console.log("Playing wake word sound (idle -> listening)");
        wakeWordAudio.current();
      }
    }

    // Update previousStatus for next comparison
    previousStatus.current = status;

    switch (status) {
      case "idle":
        setExpression("neutral");
        break;
      case "listening":
        setExpression("neutral");
        break;
      case "thinking":
        setExpression("thinking");  // Changed from "neutral" to "thinking"
        break;
      case "speaking":
        setExpression("happy");
        break;
      default:
        setExpression("neutral");
    }
  }, [status]);

  // Update mouth based on audio amplitude
  useEffect(() => {
    if (status === "speaking" && audioAmplitude > 0) {
      // Map audio amplitude (0-1) to mouth value (0-100)
      setMouthValue(Math.min(audioAmplitude * 200, 100));
    } else {
      setMouthValue(0);
    }
  }, [audioAmplitude, status]);

  // Subtle pupil movement
  useEffect(() => {
    let animationId;

    const animate = () => {
      const time = Date.now() * 0.001;
      setPupilX(Math.sin(time * 0.5) * 0.3);
      setPupilY(Math.cos(time * 0.3) * 0.3);
      animationId = requestAnimationFrame(animate);
    };

    animate();

    return () => {
      if (animationId) {
        cancelAnimationFrame(animationId);
      }
    };
  }, []);

  // Auto-scroll to latest message
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [conversationHistory, userText, aiText]);

  return (
    <div className="app-container">
      {/* Status Indicator - Top Left */}
      <div className={`status-indicator status-${status}`}>
        {status.toUpperCase()}
      </div>

      {/* Connection Status - Top Right */}
      <div className={`connection-status ${isConnected ? "connected" : "disconnected"}`}>
        {isConnected ? "● Connected" : "● Disconnected"}
      </div>

      {/* Main Content - Face Centered */}
      <div className="face-container">
        <RobotFace
          expression={expression}
          mouthValue={mouthValue}
          pupilX={pupilX}
          pupilY={pupilY}
        />
      </div>

      {/* Live Conversation - Right Column */}
      <div className="transcription-panel">
        <div className="transcription-header">
          Conversation {conversationActive && <span className="active-indicator">● ACTIVE</span>}
        </div>
        <div className="transcription-content chat-container" ref={chatContainerRef}>
          {conversationHistory.length === 0 && !userText && !aiText ? (
            <div className="transcript-placeholder">
              Say "Hey Kaira" to start a conversation...
            </div>
          ) : (
            <>
              {conversationHistory.map((msg, index) => (
                <div
                  key={`history-${index}`}
                  className={`chat-bubble ${msg.role === "user" ? "user-bubble" : "ai-bubble"}`}
                >
                  <div className="bubble-header">
                    {msg.role === "user" ? "You" : "KAIRA"}
                  </div>
                  <div className="bubble-text">{msg.text}</div>
                </div>
              ))}
              {/* Show current user input (not yet in history) - only if not empty and different from last history message */}
              {userText && userText.trim() && userText !== "..." &&
               !conversationHistory.some((m, idx) => m.role === "user" && m.text === userText && idx === conversationHistory.length - 1) && (
                <div className="chat-bubble user-bubble current">
                  <div className="bubble-header">You</div>
                  <div className="bubble-text">{userText}</div>
                </div>
              )}
              {/* Show current AI response (streaming) - only if not in history yet */}
              {aiText && aiText.trim() &&
               !conversationHistory.some((m, idx) => m.role === "assistant" && m.text === aiText && idx === conversationHistory.length - 1) && (
                <div className="chat-bubble ai-bubble current">
                  <div className="bubble-header">KAIRA</div>
                  <div className="bubble-text">{aiText}</div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default App;
