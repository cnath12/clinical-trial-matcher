import { useState } from 'react'
import { ChevronDown, ChevronUp, ExternalLink, MapPin, Users, Calendar, FlaskConical } from 'lucide-react'

function ScoreBadge({ score }) {
  let color = 'bg-gray-100 text-gray-600'
  let label = 'Unknown'

  if (score >= 80) { color = 'bg-green-100 text-green-700'; label = 'Strong Match' }
  else if (score >= 60) { color = 'bg-blue-100 text-blue-700'; label = 'Good Match' }
  else if (score >= 40) { color = 'bg-amber-100 text-amber-700'; label = 'Moderate' }
  else if (score >= 20) { color = 'bg-orange-100 text-orange-700'; label = 'Weak' }
  else if (score !== null && score !== undefined) { color = 'bg-red-100 text-red-700'; label = 'Low' }

  return (
    <div className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold ${color}`}>
      {score !== null && score !== undefined && <span>{score}</span>}
      <span>{label}</span>
    </div>
  )
}

function StatusBadge({ status }) {
  const statusMap = {
    RECRUITING: { color: 'bg-green-100 text-green-700', label: 'Recruiting' },
    NOT_YET_RECRUITING: { color: 'bg-yellow-100 text-yellow-700', label: 'Not Yet Recruiting' },
    ENROLLING_BY_INVITATION: { color: 'bg-blue-100 text-blue-700', label: 'By Invitation' },
    ACTIVE_NOT_RECRUITING: { color: 'bg-gray-100 text-gray-600', label: 'Active' },
  }
  const s = statusMap[status] || { color: 'bg-gray-100 text-gray-600', label: status }

  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${s.color}`}>
      {s.label}
    </span>
  )
}

export default function TrialCard({ trial, rank }) {
  const [expanded, setExpanded] = useState(false)

  return (
    <div className="bg-white rounded-lg border border-gray-200 overflow-hidden hover:border-gray-300 transition-colors">
      <div className="p-5">
        {/* Header row */}
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1.5 flex-wrap">
              <span className="text-xs font-mono text-gray-400">#{rank}</span>
              <code className="text-xs bg-gray-100 px-1.5 py-0.5 rounded text-gray-600">{trial.nct_id}</code>
              <StatusBadge status={trial.status} />
              {trial.phase && (
                <span className="text-xs text-gray-500">{trial.phase}</span>
              )}
            </div>
            <h3 className="text-sm font-semibold text-gray-900 leading-snug">{trial.title}</h3>
          </div>
          <div className="flex-shrink-0">
            <ScoreBadge score={trial.relevance_score} />
          </div>
        </div>

        {/* Relevance rationale */}
        {trial.relevance_rationale && (
          <p className="mt-2 text-sm text-gray-600 italic">"{trial.relevance_rationale}"</p>
        )}

        {/* Meta row */}
        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-500">
          {trial.sponsor && (
            <span className="flex items-center gap-1">
              <FlaskConical className="w-3 h-3" /> {trial.sponsor}
            </span>
          )}
          {trial.enrollment && (
            <span className="flex items-center gap-1">
              <Users className="w-3 h-3" /> {trial.enrollment} enrolled
            </span>
          )}
          {trial.start_date && (
            <span className="flex items-center gap-1">
              <Calendar className="w-3 h-3" /> Started {trial.start_date}
            </span>
          )}
          {trial.locations?.length > 0 && trial.locations[0]?.city && (
            <span className="flex items-center gap-1">
              <MapPin className="w-3 h-3" />
              {trial.locations[0].city}{trial.locations[0].state ? `, ${trial.locations[0].state}` : ''}
              {trial.locations.length > 1 && ` +${trial.locations.length - 1} more`}
            </span>
          )}
        </div>

        {/* Conditions & Interventions chips */}
        <div className="mt-3 flex flex-wrap gap-1.5">
          {trial.conditions?.slice(0, 3).map((c, i) => (
            <span key={i} className="text-xs bg-red-50 text-red-600 px-2 py-0.5 rounded-full">{c}</span>
          ))}
          {trial.interventions?.slice(0, 3).map((intv, i) => (
            <span key={i} className="text-xs bg-purple-50 text-purple-600 px-2 py-0.5 rounded-full">{intv}</span>
          ))}
        </div>

        {/* Expand/Collapse */}
        <div className="mt-3 flex items-center gap-3">
          <button
            onClick={() => setExpanded(!expanded)}
            className="text-xs text-blue-600 hover:text-blue-800 flex items-center gap-1 font-medium"
          >
            {expanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            {expanded ? 'Less Details' : 'More Details'}
          </button>
          <a
            href={trial.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-blue-600 hover:text-blue-800 flex items-center gap-1 font-medium"
          >
            <ExternalLink className="w-3.5 h-3.5" /> View on ClinicalTrials.gov
          </a>
        </div>
      </div>

      {/* Expanded details */}
      {expanded && (
        <div className="border-t border-gray-100 px-5 py-4 bg-gray-50 space-y-4">
          {trial.brief_summary && (
            <div>
              <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Summary</h4>
              <p className="text-sm text-gray-700 leading-relaxed">{trial.brief_summary}</p>
            </div>
          )}

          {trial.eligibility_criteria && (
            <div>
              <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Eligibility Criteria</h4>
              <pre className="text-xs text-gray-600 whitespace-pre-wrap leading-relaxed max-h-64 overflow-y-auto bg-white p-3 rounded border border-gray-200">
                {trial.eligibility_criteria}
              </pre>
            </div>
          )}

          <div className="flex flex-wrap gap-x-6 gap-y-2 text-xs text-gray-500">
            {trial.min_age && <span>Min Age: {trial.min_age}</span>}
            {trial.max_age && <span>Max Age: {trial.max_age}</span>}
            {trial.sex && <span>Sex: {trial.sex}</span>}
            {trial.primary_completion_date && <span>Est. Completion: {trial.primary_completion_date}</span>}
          </div>

          {trial.locations?.length > 0 && (
            <div>
              <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Locations</h4>
              <div className="space-y-1">
                {trial.locations.map((loc, i) => (
                  <p key={i} className="text-xs text-gray-600">
                    {[loc.facility, loc.city, loc.state, loc.country].filter(Boolean).join(', ')}
                  </p>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
