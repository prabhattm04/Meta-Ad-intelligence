import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Landing from './pages/Landing'
import BrandSelection from './pages/BrandSelection'
import Loading from './pages/Loading'
import Dashboard from './pages/Dashboard'
import ClusterDetail from './pages/ClusterDetail'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/select" element={<BrandSelection />} />
        <Route path="/loading" element={<Loading />} />
        <Route path="/dashboard/:id" element={<Dashboard />} />
        <Route path="/cluster/:analysisId/:clusterId" element={<ClusterDetail />} />
      </Routes>
    </BrowserRouter>
  )
}
