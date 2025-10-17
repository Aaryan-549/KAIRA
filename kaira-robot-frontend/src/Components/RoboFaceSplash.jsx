import { useState, useRef, useEffect } from "react";
import RobotFace from "./Face.jsx";
import { motion, AnimatePresence } from "framer-motion";

const RoboFaceSplash = ({ onEnterDashboard }) => {
  const [expression, setExpression] = useState("neutral");
  const [mouthValue, setMouthValue] = useState(0);
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [response, setResponse] = useState("");
  const [status, setStatus] = useState("Ready");
  const [error, setError] = useState("");

  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const audioContextRef = useRef(null);
  const analyserRef = useRef(null);
  const animationFrameRef = useRef(null);

  // Service URLs
  const STT_URL = "http://localhost:8001";
  const LLM_URL = "http://localhost:8003";
  const TTS_URL = "http://localhost:8004";

  // Initialize audio context for mouth animation
  useEffect(() => {
    audioContextRef.current = new (window.AudioContext || window.webkitAudioContext)();
    analyserRef.current = audioContextRef.current.createAnalyser();
    analyserRef.current.fftSize = 256;
    
    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
      if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
        audioContextRef.current.close();
      }
    };
  }, []);

  // Animate mouth based on audio
  const animateMouth = () => {
    if (!analyserRef.current || !isSpeaking) return;

    const dataArray = new Uint8Array(analyserRef.current.frequencyBinCount);
    analyserRef.current.getByteFrequencyData(dataArray);
    
    const average = dataArray.reduce((a, b) => a + b) / dataArray.length;
    const mouthOpenness = Math.min(100, (average / 128) * 100);
    
    setMouthValue(mouthOpenness);
    animationFrameRef.current = requestAnimationFrame(animateMouth);
  };

  // Start listening on spacebar press
  useEffect(() => {
    const handleKeyDown = async (e) => {
      if (e.code === "Space" && !isListening && !isSpeaking && !e.repeat) {
        e.preventDefault();
        await startListening();
      }
    };

    const handleKeyUp = async (e) => {
      if (e.code === "Space" && isListening) {
        e.preventDefault();
        await stopListening();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("keyup", handleKeyUp);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("keyup", handleKeyUp);
    };
  }, [isListening, isSpeaking]);

  const startListening = async () => {
    try {
      setIsListening(true);
      setStatus("Listening...");
      setError("");
      setExpression("surprised");
      audioChunksRef.current = [];

      const stream = await navigator.mediaDevices.getUserMedia({ 
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true
        }
      });
      
      mediaRecorderRef.current = new MediaRecorder(stream, {
        mimeType: "audio/webm"
      });

      mediaRecorderRef.current.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorderRef.current.start();
    } catch (err) {
      console.error('Microphone error:', err);
      setError("Microphone access denied");
      setIsListening(false);
      setExpression("sad");
      setStatus("Error");
    }
  };

  const stopListening = async () => {
    if (!mediaRecorderRef.current) return;

    return new Promise((resolve) => {
      mediaRecorderRef.current.onstop = async () => {
        setIsListening(false);
        setStatus("Processing...");
        setExpression("neutral");

        const audioBlob = new Blob(audioChunksRef.current, { type: "audio/webm" });
        
        mediaRecorderRef.current.stream.getTracks().forEach(track => track.stop());

        await transcribeAudio(audioBlob);
        resolve();
      };

      mediaRecorderRef.current.stop();
    });
  };

  const transcribeAudio = async (audioBlob) => {
    try {
      const formData = new FormData();
      formData.append("file", audioBlob, "recording.webm");

      const response = await fetch(`${STT_URL}/transcribe`, {
        method: "POST",
        body: formData
      });

      const data = await response.json();

      if (data.success && data.text) {
        setTranscript(data.text);
        setStatus("Thinking...");
        await getLLMResponse(data.text);
      } else {
        setError("Could not understand audio");
        setExpression("sad");
        setStatus("Ready");
      }
    } catch (err) {
      console.error('Transcription error:', err);
      setError("Transcription failed");
      setExpression("sad");
      setStatus("Ready");
    }
  };

  const getLLMResponse = async (text) => {
    try {
      const response = await fetch(`${LLM_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          temperature: 0.7,
          max_tokens: 1000
        })
      });

      const data = await response.json();

      if (data.success && data.response) {
        setResponse(data.response);
        setStatus("Speaking...");
        setExpression("happy");
        await speakResponse(data.response);
      } else {
        setError("Failed to get response");
        setExpression("sad");
        setStatus("Ready");
      }
    } catch (err) {
      console.error('LLM error:', err);
      setError("AI request failed");
      setExpression("sad");
      setStatus("Ready");
    }
  };

  const speakResponse = async (text) => {
    try {
      setIsSpeaking(true);

      const response = await fetch(`${TTS_URL}/synthesize_realtime`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text })
      });

      if (!response.ok) throw new Error("TTS failed");

      const audioBlob = await response.blob();
      const audioUrl = URL.createObjectURL(audioBlob);
      const audio = new Audio(audioUrl);

      // Connect audio to analyser for mouth animation
      if (audioContextRef.current.state === 'suspended') {
        await audioContextRef.current.resume();
      }

      const source = audioContextRef.current.createMediaElementSource(audio);
      source.connect(analyserRef.current);
      analyserRef.current.connect(audioContextRef.current.destination);

      audio.onplay = () => {
        animateMouth();
      };

      audio.onended = () => {
        setIsSpeaking(false);
        setMouthValue(0);
        setStatus("Ready");
        setExpression("neutral");
        if (animationFrameRef.current) {
          cancelAnimationFrame(animationFrameRef.current);
        }
        URL.revokeObjectURL(audioUrl);
      };

      await audio.play();
    } catch (err) {
      console.error('TTS error:', err);
      setError("Speech synthesis failed");
      setIsSpeaking(false);
      setExpression("sad");
      setStatus("Ready");
    }
  };

  return (
    <div className="relative w-screen h-screen overflow-hidden">
      {/* TEST - Remove this later */}

      {/* The Robot Face */}
      <RobotFace
        expression={expression}
        mouthValue={mouthValue}
        colorPalette={{
          background: "#000000",
          accent: "#06B6D4"
        }}
        autoBlink={true}
        onExpressionChange={setExpression}
      />
      
      {/* Status Overlay */}
      <div className="absolute top-0 left-0 right-0 p-6 z-50 pointer-events-none">
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          className="bg-black/60 backdrop-blur-md border border-cyan-500/30 rounded-2xl p-4 max-w-2xl mx-auto pointer-events-auto"
        >
          {/* Status Indicator */}
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-3">
              <div className={`w-3 h-3 rounded-full transition-all duration-300 ${
                isListening ? "bg-red-500 animate-pulse shadow-lg shadow-red-500/50" :
                isSpeaking ? "bg-green-500 animate-pulse shadow-lg shadow-green-500/50" :
                "bg-cyan-500 shadow-lg shadow-cyan-500/50"
              }`} />
              <span className="text-cyan-400 font-medium">{status}</span>
            </div>
            
            {/* Spacebar Indicator */}
            <AnimatePresence>
              {!isListening && !isSpeaking && (
                <motion.div
                  initial={{ opacity: 0, scale: 0.8 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.8 }}
                  className="flex items-center gap-2 text-cyan-400/70 text-sm"
                >
                  <kbd className="px-2 py-1 bg-cyan-500/20 border border-cyan-400/30 rounded text-xs">
                    Space
                  </kbd>
                  <span>Hold to talk</span>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Transcript */}
          {transcript && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              className="mb-2 overflow-hidden"
            >
              <span className="text-cyan-400/60 text-xs uppercase tracking-wide">You said:</span>
              <p className="text-white text-sm mt-1">{transcript}</p>
            </motion.div>
          )}

          {/* Response */}
          {response && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              className="mb-2 overflow-hidden"
            >
              <span className="text-cyan-400/60 text-xs uppercase tracking-wide">KAIRA:</span>
              <p className="text-white text-sm mt-1">{response}</p>
            </motion.div>
          )}

          {/* Error */}
          {error && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="text-red-400 text-sm bg-red-500/10 border border-red-500/30 rounded px-3 py-2"
            >
              {error}
            </motion.div>
          )}
        </motion.div>
      </div>

      {/* Arrow button to enter dashboard - top right */}
      <motion.button
        onClick={onEnterDashboard}
        className="absolute top-6 right-6 w-16 h-16 
                   flex items-center justify-center
                   bg-cyan-500/20 hover:bg-cyan-500/40 
                   border-2 border-cyan-400/50 rounded-full
                   text-cyan-400 font-bold text-3xl
                   transition-all duration-300
                   shadow-lg shadow-cyan-500/20
                   z-50"
        initial={{ opacity: 0, scale: 0 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 1, duration: 0.5 }}
        whileHover={{ 
          scale: 1.15,
          boxShadow: "0 0 30px rgba(6, 182, 212, 0.6)"
        }}
        whileTap={{ scale: 0.9 }}
        aria-label="Enter Dashboard"
      >
        <motion.div
          animate={{ 
            x: [0, 5, 0],
          }}
          transition={{ 
            duration: 1.5,
            repeat: Infinity,
            ease: "easeInOut"
          }}
        >
          →
        </motion.div>
      </motion.button>

      {/* Listening Animation */}
      <AnimatePresence>
        {isListening && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 pointer-events-none z-40"
          >
            <motion.div
              animate={{
                scale: [1, 1.2, 1],
                opacity: [0.3, 0.5, 0.3]
              }}
              transition={{
                duration: 1.5,
                repeat: Infinity,
                ease: "easeInOut"
              }}
              className="absolute inset-0 bg-red-500/10 rounded-full blur-3xl"
            />
          </motion.div>
        )}
      </AnimatePresence>

      {/* Speaking Animation */}
      <AnimatePresence>
        {isSpeaking && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 pointer-events-none z-40"
          >
            <motion.div
              animate={{
                scale: [1, 1.15, 1],
                opacity: [0.2, 0.4, 0.2]
              }}
              transition={{
                duration: 1,
                repeat: Infinity,
                ease: "easeInOut"
              }}
              className="absolute inset-0 bg-cyan-500/10 rounded-full blur-3xl"
            />
          </motion.div>
        )}
      </AnimatePresence>

      {/* Instructions */}
      <motion.div
        className="absolute bottom-8 left-0 right-0 text-center z-50 pointer-events-none"
        initial={{ opacity: 0 }}
        animate={{ opacity: [0, 0.7, 0] }}
        transition={{ 
          delay: 2,
          duration: 3,
          repeat: Infinity,
          repeatDelay: 2
        }}
      >
        <p className="text-cyan-400/70 text-sm">
          Press and hold SPACEBAR to talk with KAIRA • Click arrow to enter dashboard
        </p>
      </motion.div>
    </div>
  );
};

export default RoboFaceSplash;<div className="relative w-screen h-screen overflow-hidden"></div>