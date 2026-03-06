import { useState } from 'react'
import { FlaskConical, Info } from 'lucide-react'
import TrialCard from './TrialCard'

export default function TrialResults({ trials, totalFound, queryParams }) {
  const [showLowRelevance, setShowLowRelevance] = useState(false)
  const visibleTrials = (trials || []).filter(t => (t.relevance_score ?? 0) >= 50)
  const lowRelevanceTrials = (trials || []).filter(t => (t.relevance_score ?? 0) < 50 || t.relevance_score === null)
  const hiddenCount = (trials || []).length - visibleTrials.length

  if (!visibleTrials || visibleTrials.length === 0) {
    return (
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-8 text-center">
        <FlaskConical className="w-12 h-12 text-gray-300 mx-auto mb-3" />
        <h3 className="text-lg font-medium text-gray-900">No Strong Trial Matches Found</h3>
        <p className="mt-1 text-sm text-gray-500">All retrieved trials scored below 50 relevance for this patient profile.</p>
      </div>
    )
  }

  // Separate into meaningful tiers
  const strongMatches = visibleTrials.filter(t => (t.relevance_score || 0) >= 65)
  const moderateMatches = visibleTrials.filter(t => (t.relevance_score || 0) >= 50 && (t.relevance_score || 0) < 65)

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-lg font-bold text-gray-900 flex items-center gap-2">
            <FlaskConical className="w-5 h-5 text-blue-600" />
            Clinical Trial Matches
          </h2>
          <p className="text-sm text-gray-500 mt-0.5">
            {totalFound.toLocaleString()} trials found — showing {strongMatches.length} strong + {moderateMatches.length} moderate matches (scores 50+)
          </p>
          {hiddenCount > 0 && (
            <div className="mt-1">
              <p className="text-xs text-gray-400">
                {hiddenCount} low-relevance trials (score &lt; 50) hidden
              </p>
              <button
                type="button"
                onClick={() => setShowLowRelevance(v => !v)}
                className="mt-1 text-xs text-blue-600 hover:text-blue-700 underline"
              >
                {showLowRelevance ? 'Hide low-relevance trials' : 'Show low-relevance trials for comparison'}
              </button>
            </div>
          )}
        </div>
      </div>

      {/* API query debug info */}
      <details className="mb-4">
        <summary className="text-xs text-gray-400 cursor-pointer hover:text-gray-600 flex items-center gap-1">
          <Info className="w-3 h-3" /> View API query parameters
        </summary>
        <pre className="mt-2 bg-gray-100 rounded-lg p-3 text-xs text-gray-600 overflow-x-auto">
          {JSON.stringify(queryParams, null, 2)}
        </pre>
      </details>

      {/* Strong matches */}
      {strongMatches.length > 0 && (
        <div className="mb-6">
          <h3 className="text-sm font-semibold text-green-700 mb-2 flex items-center gap-1.5">
            <span className="w-2 h-2 bg-green-500 rounded-full"></span>
            Top Matches ({strongMatches.length})
          </h3>
          <div className="space-y-3">
            {strongMatches.map((trial, index) => (
              <TrialCard key={trial.nct_id} trial={trial} rank={index + 1} />
            ))}
          </div>
        </div>
      )}

      {/* Moderate matches */}
      {moderateMatches.length > 0 && (
        <div className="mb-6">
          <h3 className="text-sm font-semibold text-amber-700 mb-2 flex items-center gap-1.5">
            <span className="w-2 h-2 bg-amber-500 rounded-full"></span>
            Other Potential Matches ({moderateMatches.length})
          </h3>
          <div className="space-y-3">
            {moderateMatches.map((trial, index) => (
              <TrialCard key={trial.nct_id} trial={trial} rank={strongMatches.length + index + 1} />
            ))}
          </div>
        </div>
      )}

      {showLowRelevance && lowRelevanceTrials.length > 0 && (
        <div className="mb-6">
          <h3 className="text-sm font-semibold text-gray-500 mb-2 flex items-center gap-1.5">
            <span className="w-2 h-2 bg-gray-400 rounded-full"></span>
            Low-Relevance Trials ({lowRelevanceTrials.length})
          </h3>
          <div className="space-y-3">
            {lowRelevanceTrials.map((trial, index) => (
              <TrialCard
                key={trial.nct_id}
                trial={trial}
                rank={strongMatches.length + moderateMatches.length + index + 1}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
