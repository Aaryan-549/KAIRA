function Footer() {
  return (
    <div className="w-full px-3 py-2 waveshare:px-4 waveshare:py-3 
                    laptop-sm:px-6 laptop-sm:py-3
                    flex justify-between items-center z-10">
      <div className="text-white font-medium flex items-center gap-2
                      text-xs waveshare:text-sm">
        <span className="text-base waveshare:text-lg">🪐</span>
        <span>SATURNALIA</span>
      </div>
      <div className="text-white font-bold tracking-widest
                      text-2xl waveshare:text-3xl laptop-md:text-4xl">
        PLEX
      </div>
    </div>
  )
}

export default Footer
