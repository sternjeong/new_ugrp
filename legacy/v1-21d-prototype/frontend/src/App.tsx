import { useStore } from './lib/store'
import Header from './components/Layout/Header'
import Landing from './pages/Landing'
import DomainSelector from './components/Phase0/DomainSelector'
import Interview from './components/Phase1/Interview'
import FDVViewer from './components/Phase2/FDVViewer'
import Report from './components/Phase4/Report'

export default function App() {
  const { phase, setPhase } = useStore()

  return (
    <div className="min-h-screen bg-[#060d18]">
      {phase >= 0 && <Header phase={phase} />}
      <main>
        {phase === -1 && <Landing />}
        {phase === 0 && <DomainSelector onComplete={() => setPhase(1)} />}
        {phase === 1 && <Interview onComplete={() => setPhase(2)} />}
        {phase === 2 && <FDVViewer onComplete={() => setPhase(4)} />}
        {phase === 4 && <Report />}
      </main>
    </div>
  )
}
