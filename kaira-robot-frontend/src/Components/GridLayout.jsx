import CyanCard from './cards/CyanCard'
import BlueGradientCard from './cards/BlueGradientCard'
import DarkCard from './cards/DarkCard'
import TitleCard from './cards/TitleCard'

function GridLayout() {
  return (
    <div className="flex-1 grid grid-cols-12 auto-rows-fr gap-4 mt-6">
      
      {/* Column 1 - Left */}
      <div className="col-span-3 row-span-6 grid grid-rows-6 gap-4">
        <CyanCard className="row-span-4" />
        <DarkCard className="row-span-2" size="custom" />
      </div>
      
      {/* Column 2 - Middle Left */}
      <div className="col-span-2 row-span-6 grid grid-rows-6 gap-4">
        <DarkCard className="row-span-2" size="custom" />
        <DarkCard className="row-span-2" size="custom" />
        <DarkCard className="row-span-2" size="custom" />
      </div>
      
      {/* Column 3 - Middle Right (with stacked titles) */}
      <div className="col-span-4 row-span-6 grid grid-rows-6 gap-4">
        <DarkCard className="row-span-3" size="custom" />
        <TitleCard title="Title" className="row-span-1" size="custom" />
        <DarkCard className="row-span-1" size="custom" />
        <TitleCard title="Title" className="row-span-1" size="custom" />
      </div>
      
      {/* Column 4 - Right Blue Gradient */}
      <div className="col-span-3 row-span-6">
        <BlueGradientCard className="h-full" />
      </div>
      
    </div>
  )
}

export default GridLayout
