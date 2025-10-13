function BlueGradientCard({ children, className = "" }) {
  return (
    <div className={`bg-gradient-to-br from-blue-500 to-blue-700 rounded-3xl p-6 shadow-xl hover:shadow-blue-500/50 transition-all ${className}`}>
      <div className="w-full h-full flex items-center justify-center text-white">
        {children}
      </div>
    </div>
  )
}

export default BlueGradientCard
