import { User, Activity, Pill, MapPin, AlertCircle, Dna } from 'lucide-react'

function InfoTag({ children, color = 'gray' }) {
  const colors = {
    gray: 'bg-gray-100 text-gray-700',
    blue: 'bg-blue-50 text-blue-700',
    green: 'bg-green-50 text-green-700',
    purple: 'bg-purple-50 text-purple-700',
    amber: 'bg-amber-50 text-amber-700',
    red: 'bg-red-50 text-red-700',
  }
  return (
    <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium ${colors[color]}`}>
      {children}
    </span>
  )
}

export default function PatientProfile({ patient }) {
  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
      <div className="px-6 py-4 border-b border-gray-100 bg-blue-50">
        <div className="flex items-center gap-2">
          <User className="w-5 h-5 text-blue-600" />
          <h2 className="font-semibold text-gray-900">Extracted Patient Profile</h2>
        </div>
        {patient.summary && (
          <p className="mt-2 text-sm text-gray-700">{patient.summary}</p>
        )}
      </div>

      <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Demographics */}
        <div>
          <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-1.5">
            <User className="w-3.5 h-3.5" /> Demographics
          </h3>
          <div className="flex flex-wrap gap-2">
            {patient.age && <InfoTag color="blue">Age: {patient.age}</InfoTag>}
            {patient.sex && <InfoTag color="blue">{patient.sex}</InfoTag>}
            {patient.ecog_status !== null && patient.ecog_status !== undefined && (
              <InfoTag color="blue">ECOG: {patient.ecog_status}</InfoTag>
            )}
            {patient.location && (
              <InfoTag color="green">
                <MapPin className="w-3 h-3 mr-1 inline" />{patient.location}
              </InfoTag>
            )}
          </div>
        </div>

        {/* Diagnosis */}
        <div>
          <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-1.5">
            <Activity className="w-3.5 h-3.5" /> Diagnosis
          </h3>
          <div className="flex flex-wrap gap-2">
            {patient.primary_condition && <InfoTag color="red">{patient.primary_condition}</InfoTag>}
            {patient.stage && <InfoTag color="amber">{patient.stage}</InfoTag>}
            {patient.conditions?.filter(c => c !== patient.primary_condition).map((c, i) => (
              <InfoTag key={i}>{c}</InfoTag>
            ))}
          </div>
        </div>

        {/* Biomarkers */}
        {patient.biomarkers?.length > 0 && (
          <div>
            <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-1.5">
              <Dna className="w-3.5 h-3.5" /> Biomarkers
            </h3>
            <div className="flex flex-wrap gap-2">
              {patient.biomarkers.map((b, i) => (
                <InfoTag key={i} color="purple">{b}</InfoTag>
              ))}
            </div>
          </div>
        )}

        {/* Medications */}
        <div>
          <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-1.5">
            <Pill className="w-3.5 h-3.5" /> Medications & Treatments
          </h3>
          <div className="flex flex-wrap gap-2">
            {patient.current_medications?.map((m, i) => (
              <InfoTag key={`curr-${i}`} color="green">{m} (current)</InfoTag>
            ))}
            {patient.prior_treatments?.map((m, i) => (
              <InfoTag key={`prior-${i}`}>{m} (prior)</InfoTag>
            ))}
            {patient.proposed_interventions?.map((m, i) => (
              <InfoTag key={`prop-${i}`} color="amber">{m} (proposed)</InfoTag>
            ))}
          </div>
        </div>

        {/* Comorbidities & Allergies */}
        {(patient.comorbidities?.length > 0 || patient.allergies?.length > 0) && (
          <div className="md:col-span-2">
            <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-1.5">
              <AlertCircle className="w-3.5 h-3.5" /> Comorbidities & Allergies
            </h3>
            <div className="flex flex-wrap gap-2">
              {patient.comorbidities?.map((c, i) => (
                <InfoTag key={`comor-${i}`}>{c}</InfoTag>
              ))}
              {patient.allergies?.map((a, i) => (
                <InfoTag key={`allergy-${i}`} color="red">⚠ {a}</InfoTag>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
