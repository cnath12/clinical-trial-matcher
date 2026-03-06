export default function LoadingState({ stage }) {
  const steps = [
    { label: 'Extract patient data', key: 'Extract' },
    { label: 'Search clinical trials', key: 'Search' },
    { label: 'Rank matches', key: 'Rank' },
  ]

  const activeIndex = steps.findIndex(s => stage?.includes(s.key))

  return (
    <div className="mt-8 flex flex-col items-center justify-center py-16">
      <div className="relative">
        <div className="w-16 h-16 border-4 border-blue-200 rounded-full animate-spin border-t-blue-600" />
      </div>
      <p className="mt-6 text-sm font-medium text-gray-700">{stage || 'Processing...'}</p>
      <p className="mt-1 text-xs text-gray-400">This typically takes 15–30 seconds</p>

      <div className="mt-8 flex items-center gap-2">
        {steps.map((step, i) => (
          <div key={step.key} className="flex items-center gap-2">
            <div className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium transition-colors ${
              i <= activeIndex
                ? 'bg-blue-100 text-blue-700'
                : 'bg-gray-100 text-gray-400'
            }`}>
              <span className={`w-5 h-5 rounded-full flex items-center justify-center text-xs font-bold ${
                i < activeIndex
                  ? 'bg-blue-600 text-white'
                  : i === activeIndex
                    ? 'bg-blue-600 text-white animate-pulse'
                    : 'bg-gray-300 text-white'
              }`}>
                {i < activeIndex ? '✓' : i + 1}
              </span>
              {step.label}
            </div>
            {i < steps.length - 1 && (
              <div className={`w-8 h-0.5 ${i < activeIndex ? 'bg-blue-400' : 'bg-gray-200'}`} />
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
