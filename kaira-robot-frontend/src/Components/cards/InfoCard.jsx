function InfoCard({ title, value, icon, className = "" }) {
  // Perfect for: Quick stats, sensor data, metrics
  
  return (
    <div className={`col-span-2 row-span-2 bg-gray-800/80 rounded-3xl p-6 backdrop-blur-sm hover:scale-105 transition-transform ${className}`}>
      <div className="flex flex-col items-center justify-center h-full text-white">
        {icon && <div className="text-4xl mb-2">{icon}</div>}
        <h3 className="text-sm text-gray-400 mb-1">{title}</h3>
        <p className="text-2xl font-bold">{value}</p>
      </div>
    </div>
  )
}

export default InfoCard
