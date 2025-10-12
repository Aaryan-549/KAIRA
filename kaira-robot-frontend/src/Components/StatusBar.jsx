function StatusBar() {
  // Props you can add later: isLive, status, robotName
  
  return (
    <div className="absolute top-6 right-6 flex items-center gap-3 z-10">
      <div className="flex gap-2">
        <div className="w-4 h-4 bg-green-400 rounded-full animate-pulse"></div>
        <div className="w-4 h-4 bg-pink-400 rounded-full animate-pulse"></div>
        <div className="w-4 h-4 bg-red-400 rounded-full animate-pulse"></div>
      </div>
      <span className="text-white text-sm font-medium">
        K.A.I.R.A is live
      </span>
    </div>
  )
}

export default StatusBar
