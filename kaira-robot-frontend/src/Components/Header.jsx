function Header() {
  return (
    <div className="text-center mb-2 waveshare:mb-3 laptop-sm:mb-4">
      <h2 className="text-cyan-400 font-light tracking-wide
                     text-sm waveshare:text-base
                     laptop-sm:text-lg
                     mb-1">
        Hey There
      </h2>
      <h1 className="text-white font-bold tracking-wide
                     text-3xl waveshare:text-4xl
                     laptop-sm:text-5xl
                     laptop-md:text-6xl" 
          style={{ fontFamily: "'Caveat', cursive" }}>
        I'm K.A.I.R.A Robot
      </h1>
    </div>
  )
}

export default Header
