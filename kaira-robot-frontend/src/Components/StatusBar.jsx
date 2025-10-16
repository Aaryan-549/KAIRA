function StatusBar() {
  return (
    <div className="absolute top-3 right-3 waveshare:top-4 waveshare:right-4 
                    laptop-sm:top-6 laptop-sm:right-6 
                    flex items-center gap-2 waveshare:gap-3 z-10">
      <div className="flex gap-1.5 waveshare:gap-2">
        <div className="w-3 h-3 waveshare:w-4 waveshare:h-4 
                        bg-green-400 rounded-full animate-pulse"></div>
        <div className="w-3 h-3 waveshare:w-4 waveshare:h-4 
                        bg-pink-400 rounded-full animate-pulse"></div>
        <div className="w-3 h-3 waveshare:w-4 waveshare:h-4 
                        bg-red-400 rounded-full animate-pulse"></div>
      </div>
      <span className="text-white font-medium
                      text-xs waveshare:text-sm">
        K.A.I.R.A is live
      </span>
    </div>
  )
}

export default StatusBar
