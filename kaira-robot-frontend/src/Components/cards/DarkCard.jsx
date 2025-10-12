function DarkCard({ children, className = "", size = "custom" }) {
  return (
    <div className={`bg-gray-900/90 rounded-3xl p-6 backdrop-blur-sm border border-gray-800/50 hover:bg-gray-800/90 transition-all ${className}`}>
      <div className="w-full h-full flex items-center justify-center text-gray-500">
        {children}
      </div>
    </div>
  )
}

export default DarkCard
