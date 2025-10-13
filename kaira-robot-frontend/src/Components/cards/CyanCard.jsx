function CyanCard({ children, className = "" }) {
  return (
    <div className={`bg-cyan-400 rounded-3xl p-6 shadow-lg hover:shadow-cyan-500/50 transition-all ${className}`}>
      <div className="w-full h-full flex items-center justify-center">
        {children}
      </div>
    </div>
  )
}

export default CyanCard
