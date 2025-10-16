import CyanCard from './cards/CyanCard'
import BlueGradientCard from './cards/BlueGradientCard'
import DarkCard from './cards/DarkCard'
import TitleCard from './cards/TitleCard'

function GridLayout() {
  return (
    // Add max-width and proper containment
    <div className="flex-1 w-full max-w-full 
                    grid grid-cols-12 auto-rows-fr 
                    gap-2 waveshare:gap-3 
                    laptop-sm:gap-4 
                    laptop-md:gap-5
                    mb-3 waveshare:mb-4 
                    laptop-sm:mb-5 
                    laptop-md:mb-6
                    overflow-hidden">
      
      {/* Column 1 - Left */}
      <div className="col-span-3 row-span-6 grid grid-rows-6 
                      gap-2 waveshare:gap-3 
                      laptop-sm:gap-4
                      min-w-0">
        <CyanCard className="row-span-4">
          <div className="relative">
            <div className="w-16 h-16 waveshare:w-20 waveshare:h-20 
                            laptop-sm:w-24 laptop-sm:h-24 
                            laptop-md:w-28 laptop-md:h-28
                            bg-white/20 rounded-full flex items-center justify-center">
              <div className="w-12 h-12 waveshare:w-14 waveshare:h-14 
                              laptop-sm:w-16 laptop-sm:h-16 
                              laptop-md:w-20 laptop-md:h-20
                              bg-blue-900 rounded-full flex items-center justify-center">
                <div className="w-3 h-3 waveshare:w-4 waveshare:h-4 
                                laptop-sm:w-4 laptop-sm:h-4 
                                bg-white rounded-full animate-pulse"></div>
              </div>
            </div>
          </div>
        </CyanCard>
        
        <DarkCard className="row-span-2" size="custom">
          <div className="text-center">
            <div className="text-xl waveshare:text-2xl 
                            laptop-sm:text-2xl 
                            laptop-md:text-3xl mb-1 waveshare:mb-2">📷</div>
            <p className="text-gray-400 
                          text-xs waveshare:text-sm 
                          laptop-md:text-base">Camera</p>
          </div>
        </DarkCard>
      </div>
      
      {/* Column 2 - Middle Left */}
      <div className="col-span-2 row-span-6 grid grid-rows-6 
                      gap-2 waveshare:gap-3 
                      laptop-sm:gap-4
                      min-w-0">
        <DarkCard className="row-span-2" size="custom">
          <div className="text-center">
            <div className="text-xl waveshare:text-2xl 
                            laptop-md:text-3xl mb-1">🔋</div>
            <p className="text-cyan-400 font-bold
                          text-base waveshare:text-lg 
                          laptop-md:text-xl">89%</p>
            <p className="text-gray-500 
                          text-[10px] waveshare:text-xs 
                          laptop-md:text-sm">Battery</p>
          </div>
        </DarkCard>
        
        <DarkCard className="row-span-2" size="custom">
          <div className="text-center">
            <div className="text-xl waveshare:text-2xl 
                            laptop-md:text-3xl mb-1">🧠</div>
            <p className="text-cyan-400 font-bold
                          text-base waveshare:text-lg 
                          laptop-md:text-xl">67%</p>
            <p className="text-gray-500 
                          text-[10px] waveshare:text-xs 
                          laptop-md:text-sm">CPU Usage</p>
          </div>
        </DarkCard>
        
        <DarkCard className="row-span-2" size="custom">
          <div className="text-center">
            <div className="text-xl waveshare:text-2xl 
                            laptop-md:text-3xl mb-1">🌡️</div>
            <p className="text-cyan-400 font-bold
                          text-base waveshare:text-lg 
                          laptop-md:text-xl">42°C</p>
            <p className="text-gray-500 
                          text-[10px] waveshare:text-xs 
                          laptop-md:text-sm">Temperature</p>
          </div>
        </DarkCard>
      </div>
      
      {/* Column 3 - Middle Right */}
      <div className="col-span-4 row-span-6 grid grid-rows-6 
                      gap-2 waveshare:gap-3 
                      laptop-sm:gap-4
                      min-w-0">
        <DarkCard className="row-span-3" size="custom">
          <div className="flex flex-col h-full p-1 waveshare:p-2 laptop-sm:p-3">
            <div className="flex items-center justify-between mb-2 waveshare:mb-3">
              <h3 className="text-cyan-400 font-semibold
                            text-xs waveshare:text-sm 
                            laptop-md:text-base">Chat</h3>
              <div className="w-1.5 h-1.5 waveshare:w-2 waveshare:h-2 
                              bg-green-400 rounded-full animate-pulse"></div>
            </div>
            <div className="space-y-1.5 waveshare:space-y-2 flex-1 overflow-hidden">
              <div className="bg-cyan-500/20 rounded-lg 
                              p-1.5 waveshare:p-2 
                              laptop-md:p-3">
                <p className="text-cyan-300 
                              text-[10px] waveshare:text-xs 
                              laptop-md:text-sm break-words">Hello K.A.I.R.A!</p>
              </div>
              <div className="bg-blue-500/20 rounded-lg 
                              p-1.5 waveshare:p-2 
                              laptop-md:p-3">
                <p className="text-blue-300 
                              text-[10px] waveshare:text-xs 
                              laptop-md:text-sm break-words">Hi! How can I help?</p>
              </div>
            </div>
          </div>
        </DarkCard>
        
        <TitleCard title="Voice Commands" className="row-span-1" size="custom" />
        
        <DarkCard className="row-span-1" size="custom">
          <div className="flex items-center justify-around">
            <button className="p-1.5 waveshare:p-2 laptop-md:p-3 
                              bg-cyan-500/20 rounded-full 
                              hover:bg-cyan-500/40 transition-colors
                              text-base waveshare:text-lg laptop-md:text-2xl
                              flex-shrink-0">
              🎤
            </button>
            <button className="p-1.5 waveshare:p-2 laptop-md:p-3 
                              bg-blue-500/20 rounded-full 
                              hover:bg-blue-500/40 transition-colors
                              text-base waveshare:text-lg laptop-md:text-2xl
                              flex-shrink-0">
              ⏸️
            </button>
            <button className="p-1.5 waveshare:p-2 laptop-md:p-3 
                              bg-purple-500/20 rounded-full 
                              hover:bg-purple-500/40 transition-colors
                              text-base waveshare:text-lg laptop-md:text-2xl
                              flex-shrink-0">
              ⚙️
            </button>
          </div>
        </DarkCard>
        
        <TitleCard title="System Status" className="row-span-1" size="custom" />
      </div>
      
      {/* Column 4 - Right Blue Gradient */}
      <div className="col-span-3 row-span-6 min-w-0">
        <BlueGradientCard className="h-full">
          <div className="flex flex-col items-center justify-center 
                          space-y-2 waveshare:space-y-3 
                          laptop-sm:space-y-4
                          overflow-hidden">
            <div className="w-12 h-12 waveshare:w-16 waveshare:h-16 
                            laptop-sm:w-20 laptop-sm:h-20 
                            laptop-md:w-24 laptop-md:h-24
                            rounded-full bg-white/20 flex items-center justify-center 
                            border-2 border-white/30 flex-shrink-0">
              <span className="text-xl waveshare:text-2xl 
                              laptop-sm:text-3xl 
                              laptop-md:text-4xl">👤</span>
            </div>
            <div className="text-center">
              <h3 className="text-white font-bold
                            text-sm waveshare:text-base 
                            laptop-sm:text-lg 
                            laptop-md:text-xl truncate">Guest User</h3>
              <p className="text-blue-200 
                            text-[10px] waveshare:text-xs 
                            laptop-md:text-sm">Session: 00:23:47</p>
            </div>
            <div className="grid grid-cols-1 
                            gap-2 waveshare:gap-3 
                            w-full max-w-[90%]">
              <div className="bg-white/10 rounded-lg 
                              p-2 waveshare:p-3 text-center">
                <p className="text-white font-bold
                              text-sm waveshare:text-base 
                              laptop-md:text-lg">24</p>
                <p className="text-blue-200 
                              text-[10px] waveshare:text-xs truncate">Interactions</p>
              </div>
              <div className="bg-white/10 rounded-lg 
                              p-2 waveshare:p-3 text-center">
                <p className="text-white 
                              text-sm waveshare:text-base 
                              laptop-md:text-lg">😊</p>
                <p className="text-blue-200 
                              text-[10px] waveshare:text-xs">Mood</p>
              </div>
            </div>
          </div>
        </BlueGradientCard>
      </div>
      
    </div>
  )
}

export default GridLayout
