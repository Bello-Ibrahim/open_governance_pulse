export function Footer() {
  return (
    <footer className="bg-gray-50 border-t border-gray-200">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          <div>
            <h3 className="font-bold text-gray-900 mb-4">OpenGov Pulse</h3>
            <p className="text-sm text-gray-600">
              Promoting transparency and accountability in government through real-time data access.
            </p>
          </div>

          <div>
            <h4 className="font-semibold text-gray-900 mb-4">Government Arms</h4>
            <ul className="space-y-2 text-sm text-gray-600">
              <li><a href="/budget" className="hover:text-primary-600">Executive - Budgets</a></li>
              <li><a href="/legislative" className="hover:text-primary-600">Legislative - Bills</a></li>
              <li><a href="/judicial" className="hover:text-primary-600">Judicial - Courts</a></li>
            </ul>
          </div>

          <div>
            <h4 className="font-semibold text-gray-900 mb-4">Citizen Services</h4>
            <ul className="space-y-2 text-sm text-gray-600">
              <li><a href="/citizen/grievances" className="hover:text-primary-600">Submit Grievance</a></li>
              <li><a href="/citizen/feedback" className="hover:text-primary-600">Give Feedback</a></li>
              <li><a href="/citizen/whistleblower" className="hover:text-primary-600">Whistleblower Channel</a></li>
            </ul>
          </div>

          <div>
            <h4 className="font-semibold text-gray-900 mb-4">Open Data</h4>
            <ul className="space-y-2 text-sm text-gray-600">
              <li><a href="/data" className="hover:text-primary-600">Datasets</a></li>
              <li><a href="/data/api" className="hover:text-primary-600">API Documentation</a></li>
              <li><a href="/anomalies" className="hover:text-primary-600">Anomaly Reports</a></li>
            </ul>
          </div>
        </div>

        <div className="mt-8 pt-8 border-t border-gray-200 text-center text-sm text-gray-600">
          <p>OpenGov Pulse - Government Transparency Platform</p>
          <p className="mt-1">Data provided under Open Government License</p>
        </div>
      </div>
    </footer>
  );
}
