function TitleCard({ title = "Title", children, className = "", size = "custom" }) {
  return (
    <div className={`bg-gray-700/60 backdrop-blur-sm 
                    rounded-2xl waveshare:rounded-3xl 
                    px-3 py-2 waveshare:px-4 waveshare:py-3 
                    border border-gray-600/30 transition-all duration-300 
                    hover:bg-gray-600/60 ${className}`}>
      <div className="w-full h-full flex flex-col items-center justify-center">
        <span className="text-white font-semibold tracking-wide
                        text-xs waveshare:text-sm 
                        laptop-md:text-base">{title}</span>
        {children}
      </div>
    </div>
  )
}

export default TitleCard
