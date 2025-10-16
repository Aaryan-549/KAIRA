import { useState } from "react";
import RobotFace from "./Face";
import { motion } from "framer-motion";

const RoboFaceSplash = ({ onEnterDashboard }) => {
  const [expression, setExpression] = useState("neutral");
  const [mouthValue, setMouthValue] = useState(0);

  return (
    <div className="relative w-screen h-screen overflow-hidden">
      {/* The exact RobotFace component */}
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

      {/* Optional: Instruction text */}
      <motion.div
        className="absolute bottom-8 left-0 right-0 text-center z-50"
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
          Click anywhere to change expression • Click arrow to enter dashboard
        </p>
      </motion.div>
    </div>
  );
};

export default RoboFaceSplash;
