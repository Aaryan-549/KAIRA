import Header from './components/Header'
import StatusBar from './components/StatusBar'
import TimeWidget from './components/TimeWidget'
import Footer from './components/Footer'
import GridLayout from './components/GridLayout'
import './App.css'

function App() {
  return (
    <div className="w-screen h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-blue-950 overflow-hidden relative">
      
      <TimeWidget />
      <StatusBar />
      
      <div className="h-full flex flex-col justify-between px-8 py-6">
        <div className="flex-1 flex flex-col pt-16">
          <Header />
          <GridLayout />
        </div>
        <Footer />
      </div>
      
    </div>
  )
}

export default App
