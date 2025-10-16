function DarkCard({ children, className = "", size = "custom" }) {
  return (
    <div className={`bg-gray-900/70 backdrop-blur-sm 
                    rounded-2xl waveshare:rounded-3xl 
                    p-2 waveshare:p-3 
                    laptop-sm:p-4 
                    border border-gray-800/30 hover:border-gray-700/50 
                    transition-all duration-300 ${className}`}>
      <div className="w-full h-full flex items-center justify-center">
        {children}
      </div>
    </div>
  )
}

export default DarkCard
