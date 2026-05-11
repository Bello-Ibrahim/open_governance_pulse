'use client';

import { useState } from 'react';
import { Send, Search, CheckCircle } from 'lucide-react';

export default function GrievancesPage() {
  const [formData, setFormData] = useState({
    agency_code: '',
    agency_name: '',
    category: '',
    description: '',
    region: '',
    is_anonymous: false,
  });
  const [trackingNumber, setTrackingNumber] = useState('');
  const [submitted, setSubmitted] = useState(false);
  const [trackResult, setTrackResult] = useState<any>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitted(true);
  };

  const handleTrack = (e: React.FormEvent) => {
    e.preventDefault();
    setTrackResult({
      tracking_number: trackingNumber,
      status: 'IN_PROGRESS',
      agency_name: 'Ministry of Works',
      submitted_at: '2024-01-15T10:30:00Z',
      acknowledged_at: '2024-01-16T09:00:00Z',
    });
  };

  if (submitted) {
    return (
      <div className="max-w-2xl mx-auto px-4 py-16 text-center">
        <div className="w-16 h-16 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-4">
          <CheckCircle className="w-8 h-8 text-green-600" />
        </div>
        <h2 className="text-2xl font-bold text-gray-900 mb-2">
          Grievance Submitted Successfully
        </h2>
        <p className="text-gray-600 mb-4">
          Your tracking number is:
        </p>
        <p className="text-2xl font-mono font-bold text-primary-600 mb-8">
          GRV-20240115-ABC123
        </p>
        <p className="text-sm text-gray-500 mb-8">
          Save this number to track the status of your grievance.
        </p>
        <button
          onClick={() => setSubmitted(false)}
          className="btn-primary"
        >
          Submit Another Grievance
        </button>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <h1 className="text-3xl font-bold text-gray-900 mb-2">
        Citizen Grievance Portal
      </h1>
      <p className="text-gray-600 mb-8">
        Submit complaints or track existing grievances
      </p>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="card">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">
            Submit a Grievance
          </h2>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Agency/Ministry
              </label>
              <select
                value={formData.agency_code}
                onChange={(e) =>
                  setFormData({ ...formData, agency_code: e.target.value })
                }
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
                required
              >
                <option value="">Select agency...</option>
                <option value="WORKS">Ministry of Works</option>
                <option value="HEALTH">Ministry of Health</option>
                <option value="EDUCATION">Ministry of Education</option>
                <option value="TRANSPORT">Ministry of Transport</option>
                <option value="POWER">Ministry of Power</option>
                <option value="OTHER">Other</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Category
              </label>
              <select
                value={formData.category}
                onChange={(e) =>
                  setFormData({ ...formData, category: e.target.value })
                }
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
                required
              >
                <option value="">Select category...</option>
                <option value="SERVICE_DELAY">Service Delay</option>
                <option value="CORRUPTION">Corruption</option>
                <option value="POOR_SERVICE">Poor Service Quality</option>
                <option value="INFRASTRUCTURE">Infrastructure Issue</option>
                <option value="OTHER">Other</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Region/State
              </label>
              <input
                type="text"
                value={formData.region}
                onChange={(e) =>
                  setFormData({ ...formData, region: e.target.value })
                }
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
                placeholder="e.g., Lagos"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Description
              </label>
              <textarea
                value={formData.description}
                onChange={(e) =>
                  setFormData({ ...formData, description: e.target.value })
                }
                rows={4}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
                placeholder="Describe your grievance in detail..."
                required
              />
            </div>

            <div className="flex items-center">
              <input
                type="checkbox"
                id="anonymous"
                checked={formData.is_anonymous}
                onChange={(e) =>
                  setFormData({ ...formData, is_anonymous: e.target.checked })
                }
                className="h-4 w-4 text-primary-600 border-gray-300 rounded"
              />
              <label
                htmlFor="anonymous"
                className="ml-2 text-sm text-gray-600"
              >
                Submit anonymously
              </label>
            </div>

            <button type="submit" className="btn-primary w-full flex items-center justify-center">
              <Send className="w-4 h-4 mr-2" />
              Submit Grievance
            </button>
          </form>
        </div>

        <div className="card">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">
            Track Your Grievance
          </h2>
          <form onSubmit={handleTrack} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Tracking Number
              </label>
              <input
                type="text"
                value={trackingNumber}
                onChange={(e) => setTrackingNumber(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
                placeholder="e.g., GRV-20240115-ABC123"
              />
            </div>
            <button type="submit" className="btn-secondary w-full flex items-center justify-center">
              <Search className="w-4 h-4 mr-2" />
              Track Status
            </button>
          </form>

          {trackResult && (
            <div className="mt-6 p-4 bg-gray-50 rounded-lg">
              <h3 className="font-semibold text-gray-900 mb-3">
                Grievance Status
              </h3>
              <dl className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <dt className="text-gray-500">Tracking #</dt>
                  <dd className="font-medium">{trackResult.tracking_number}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-gray-500">Agency</dt>
                  <dd>{trackResult.agency_name}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-gray-500">Status</dt>
                  <dd>
                    <span className="px-2 py-1 bg-yellow-100 text-yellow-700 text-xs font-medium rounded-full">
                      {trackResult.status}
                    </span>
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-gray-500">Submitted</dt>
                  <dd>{new Date(trackResult.submitted_at).toLocaleDateString()}</dd>
                </div>
                {trackResult.acknowledged_at && (
                  <div className="flex justify-between">
                    <dt className="text-gray-500">Acknowledged</dt>
                    <dd>{new Date(trackResult.acknowledged_at).toLocaleDateString()}</dd>
                  </div>
                )}
              </dl>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
