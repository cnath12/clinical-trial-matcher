import { FlaskConical } from 'lucide-react'

export default function Header() {
  return (
    <header className="bg-white border-b border-gray-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
        <div className="flex items-center gap-3">
          <div className="bg-blue-600 p-2 rounded-lg">
            <FlaskConical className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-gray-900">Clinical Trial Matcher</h1>
            <p className="text-sm text-gray-500">AI-powered clinical trial matching from patient conversations</p>
          </div>
        </div>
      </div>
    </header>
  )
}
