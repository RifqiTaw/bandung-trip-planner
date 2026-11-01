import { BrowserRouter, Link, Route, Routes } from 'react-router'
import { Layout } from './components/Layout'
import { DraftProvider } from './lib/draft'
import { ExplorePage } from './pages/ExplorePage'
import { PlaceDetailPage } from './pages/PlaceDetailPage'
import { PlannerPage } from './pages/PlannerPage'
import { TripPage } from './pages/TripPage'

function NotFound() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-20 text-center">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <Link to="/" className="mt-3 inline-block font-semibold text-emerald-800 underline">
        Back to the attractions
      </Link>
    </div>
  )
}

function App() {
  return (
    <BrowserRouter>
      <DraftProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<ExplorePage />} />
            <Route path="places/:slug" element={<PlaceDetailPage />} />
            <Route path="plan" element={<PlannerPage />} />
            <Route path="trip" element={<TripPage />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </DraftProvider>
    </BrowserRouter>
  )
}

export default App
