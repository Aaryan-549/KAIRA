import { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import RoboFaceSplash from './components/RoboFaceSplash'
import Header from './components/Header'
import StatusBar from './components/StatusBar'
import TimeWidget from './components/TimeWidget'
import Footer from './components/Footer'
import GridLayout from './components/GridLayout'
import './App.css'

function App() {
  const [showSplash, setShowSplash] = useState(true)

  const handleEnterDashboard = () => {
    setShowSplash(false)
  }

  return (
    <div className="w-screen h-screen overflow-hidden">
      <AnimatePresence mode="wait">
        {showSplash ? (
          <motion.div
            key="splash"
            className="w-full h-full"
            initial={{ opacity: 1 }}
            exit={{ opacity: 0, scale: 0.95 }}
            transition={{ duration: 0.5 }}
          >
            <RoboFaceSplash onEnterDashboard={handleEnterDashboard} />
          </motion.div>
        ) : (
          <motion.div 
            key="dashboard"
            className="w-full h-full bg-gradient-to-br from-slate-950 via-slate-900 to-blue-950 
                       overflow-hidden relative flex flex-col"
            initial={{ opacity: 0, scale: 1.05 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.5 }}
          >
            <TimeWidget />
            <StatusBar />
            
            {/* Reduced padding for better fit */}
            <div className="flex-1 flex flex-col 
                            px-2 py-2
                            pt-8 waveshare:pt-10 
                            laptop-sm:pt-12 
                            laptop-md:pt-14
                            pb-2
                            overflow-hidden w-full">
              <Header />
              <GridLayout />
            </div>
            
            <Footer />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default App
