import { useState } from 'react'
import Header from './components/Header'
import TranscriptInput from './components/TranscriptInput'
import PatientProfile from './components/PatientProfile'
import TrialResults from './components/TrialResults'
import LoadingState from './components/LoadingState'

const API_BASE = import.meta.env.VITE_API_URL || ''

export default function App() {
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [loadingStage, setLoadingStage] = useState('')

  const analyzeTranscript = async (transcript) => {
    setLoading(true)
    setError(null)
    setResults(null)
    setLoadingStage('Extracting patient data from transcript...')

    try {
      const response = await fetch(`${API_BASE}/api/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ transcript }),
      })

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}))
        throw new Error(errData.detail || `Server error: ${response.status}`)
      }

      setLoadingStage('Ranking trial matches...')
      const data = await response.json()
      setResults(data)
    } catch (err) {
      setError(err.message || 'Something went wrong. Please try again.')
    } finally {
      setLoading(false)
      setLoadingStage('')
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Header />

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <TranscriptInput onSubmit={analyzeTranscript} loading={loading} />

        {loading && <LoadingState stage={loadingStage} />}

        {error && (
          <div className="mt-6 bg-red-50 border border-red-200 rounded-lg p-4">
            <p className="text-red-800 text-sm font-medium">Error</p>
            <p className="text-red-600 text-sm mt-1">{error}</p>
          </div>
        )}

        {results && (
          <div className="mt-8 space-y-8">
            <PatientProfile patient={results.patient_data} />
            <TrialResults
              trials={results.trials}
              totalFound={results.total_found}
              queryParams={results.query_params_used}
            />
          </div>
        )}
      </main>

      <footer className="border-t border-gray-200 mt-16 py-8 text-center text-sm text-gray-500">
        <p>Clinical Trial Matcher — For demonstration purposes only. Not medical advice.</p>
        <p className="mt-1">Data sourced from <a href="https://clinicaltrials.gov" target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:underline">ClinicalTrials.gov</a></p>
      </footer>
    </div>
  )
}
