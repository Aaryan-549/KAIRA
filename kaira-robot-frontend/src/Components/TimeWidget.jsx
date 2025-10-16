import { useState, useEffect } from 'react'

function TimeWidget() {
  const [currentTime, setCurrentTime] = useState(new Date())
  
  useEffect(() => {
    const timer = setInterval(() => {
      setCurrentTime(new Date())
    }, 60000)
    
    return () => clearInterval(timer)
  }, [])
  
  const formatDate = () => {
    const options = { 
      day: 'numeric', 
      month: 'long', 
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
      hour12: true
    }
    return currentTime.toLocaleString('en-US', options).toUpperCase()
  }
  
  const getTimeIcon = () => {
    const hour = currentTime.getHours()
    if (hour >= 6 && hour < 18) return '☀️'
    return '🌙'
  }
  
  return (
    <div className="absolute top-3 left-3 waveshare:top-4 waveshare:left-4 
                    laptop-sm:top-6 laptop-sm:left-6 
                    flex items-center gap-2 waveshare:gap-3 text-white z-10">
      <span className="text-2xl waveshare:text-3xl laptop-md:text-4xl">{getTimeIcon()}</span>
      <span className="text-[10px] waveshare:text-xs 
                      laptop-sm:text-sm font-medium">{formatDate()}</span>
    </div>
  )
}

export default TimeWidget
