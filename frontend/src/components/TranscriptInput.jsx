import { useState } from 'react'
import { FileText, Sparkles, RotateCcw } from 'lucide-react'
import { sampleTranscript } from '../data/sampleTranscript'

export default function TranscriptInput({ onSubmit, loading }) {
  const [transcript, setTranscript] = useState('')
  const [usingSample, setUsingSample] = useState(false)

  const loadSample = () => {
    setTranscript(sampleTranscript)
    setUsingSample(true)
  }

  const clearTranscript = () => {
    setTranscript('')
    setUsingSample(false)
  }

  const handleSubmit = (e) => {
    e.preventDefault()
    if (transcript.trim().length > 50) {
      onSubmit(transcript.trim())
    }
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
      <div className="px-6 py-4 border-b border-gray-100 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FileText className="w-5 h-5 text-gray-600" />
          <h2 className="font-semibold text-gray-900">Patient-Doctor Transcript</h2>
        </div>
        <div className="flex gap-2">
          {!usingSample ? (
            <button
              type="button"
              onClick={loadSample}
              className="text-sm px-3 py-1.5 rounded-md bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors"
            >
              Load Sample Transcript
            </button>
          ) : (
            <button
              type="button"
              onClick={clearTranscript}
              className="text-sm px-3 py-1.5 rounded-md bg-gray-100 text-gray-700 hover:bg-gray-200 transition-colors flex items-center gap-1"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Clear
            </button>
          )}
        </div>
      </div>

      <div className="p-6">
        <textarea
          value={transcript}
          onChange={(e) => { setTranscript(e.target.value); setUsingSample(false) }}
          placeholder="Paste a patient-doctor conversation transcript here, or click 'Load Sample Transcript' to try a demo..."
          rows={12}
          className="w-full rounded-lg border border-gray-300 px-4 py-3 text-sm text-gray-800 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-y font-mono leading-relaxed"
        />

        <div className="mt-4 flex items-center justify-between">
          <p className="text-xs text-gray-400">
            {transcript.length > 0 ? `${transcript.length.toLocaleString()} characters` : 'Minimum 50 characters required'}
          </p>
          <button
            type="button"
            onClick={handleSubmit}
            disabled={loading || transcript.trim().length < 50}
            className="inline-flex items-center gap-2 px-5 py-2.5 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <Sparkles className="w-4 h-4" />
            {loading ? 'Analyzing...' : 'Find Matching Trials'}
          </button>
        </div>
      </div>
    </div>
  )
}
