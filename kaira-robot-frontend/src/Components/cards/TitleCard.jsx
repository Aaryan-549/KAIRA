function TitleCard({ title = "Title", children, className = "", size = "custom" }) {
  return (
    <div className={`bg-gray-700/80 rounded-3xl px-6 py-4 backdrop-blur-sm border border-gray-600/50 hover:bg-gray-600/80 transition-all ${className}`}>
      <div className="w-full h-full flex items-center justify-center">
        <span className="text-white text-xl font-semibold">{title}</span>
        {children}
      </div>
    </div>
  )
}

export default TitleCard
