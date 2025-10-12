import { useState, useEffect } from 'react'

function TimeWidget() {
  const [currentTime, setCurrentTime] = useState(new Date())
  
  useEffect(() => {
    // Update time every minute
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
    <div className="absolute top-6 left-6 flex items-center gap-3 text-white z-10">
      <span className="text-4xl">{getTimeIcon()}</span>
      <span className="text-sm font-medium">{formatDate()}</span>
    </div>
  )
}

export default TimeWidget
