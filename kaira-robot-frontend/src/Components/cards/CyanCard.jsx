function CyanCard({ children, className = "" }) {
  return (
    <div className={`bg-gradient-to-br from-cyan-400 to-cyan-500 
                    rounded-2xl waveshare:rounded-3xl 
                    p-3 waveshare:p-4 
                    laptop-sm:p-6 
                    shadow-lg hover:shadow-cyan-500/30 transition-all duration-300 ${className}`}>
      <div className="w-full h-full flex items-center justify-center">
        {children}
      </div>
    </div>
  )
}

export default CyanCard
