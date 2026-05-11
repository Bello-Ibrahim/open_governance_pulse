'use client';

import { useState } from 'react';
import { AlertTriangle, CheckCircle, XCircle, Filter, RefreshCw } from 'lucide-react';
import { StatCard } from '@/components/ui/StatCard';
import { SeverityChart } from '@/components/charts/SeverityChart';
import { DataTable } from '@/components/ui/DataTable';

const mockAlerts = [
  {
    id: '1',
    entity_type: 'PROCUREMENT',
    anomaly_type: 'SINGLE_BIDDER_HIGH_VALUE',
    severity: 'HIGH',
    description: 'Single bidder contract worth ₦450B',
    ai_explanation: 'This high-value contract was awarded with only one bidder, which may indicate limited competition or potential bid rigging. The contract value is significantly above the threshold for competitive bidding.',
    is_reviewed: false,
    created_at: '2024-01-15T10:30:00Z',
  },
  {
    id: '2',
    entity_type: 'PROCUREMENT',
    anomaly_type: 'VALUE_OVERRUN',
    severity: 'MEDIUM',
    description: 'Contract value exceeds estimate by 45%',
    ai_explanation: 'The awarded contract value significantly exceeds the original estimate, which may indicate poor planning, scope changes, or potential manipulation of contract terms.',
    is_reviewed: false,
    created_at: '2024-01-14T14:20:00Z',
  },
  {
    id: '3',
    entity_type: 'VENDOR',
    anomaly_type: 'REPEAT_VENDOR_CONCENTRATION',
    severity: 'MEDIUM',
    description: 'Vendor won 35% of contracts from Works Ministry',
    ai_explanation: 'A single vendor has won a disproportionate share of contracts from one ministry, which may indicate favoritism or insufficient competition in the procurement process.',
    is_reviewed: true,
    is_false_positive: false,
    created_at: '2024-01-13T09:15:00Z',
  },
  {
    id: '4',
    entity_type: 'SPENDING',
    anomaly_type: 'FISCAL_YEAR_END_SURGE',
    severity: 'LOW',
    description: 'Large December spending of ₦180B',
    ai_explanation: 'Unusually high spending recorded in December, which is a common pattern at fiscal year end but may warrant review to ensure proper budget utilization.',
    is_reviewed: true,
    is_false_positive: true,
    created_at: '2024-01-12T16:45:00Z',
  },
];

const mockSeverityData = {
  CRITICAL: 2,
  HIGH: 8,
  MEDIUM: 15,
  LOW: 12,
};

export default function AnomaliesPage() {
  const [selectedAlert, setSelectedAlert] = useState<any>(null);
  const [filter, setFilter] = useState({
    severity: '',
    is_reviewed: '',
  });

  const alertColumns = [
    {
      key: 'severity',
      header: 'Severity',
      render: (value: string) => (
        <span
          className={`px-2 py-1 text-xs font-medium rounded-full ${
            value === 'CRITICAL'
              ? 'bg-red-100 text-red-700'
              : value === 'HIGH'
              ? 'bg-orange-100 text-orange-700'
              : value === 'MEDIUM'
              ? 'bg-yellow-100 text-yellow-700'
              : 'bg-green-100 text-green-700'
          }`}
        >
          {value}
        </span>
      ),
    },
    { key: 'anomaly_type', header: 'Type' },
    { key: 'entity_type', header: 'Entity' },
    { key: 'description', header: 'Description', className: 'max-w-xs truncate' },
    {
      key: 'is_reviewed',
      header: 'Status',
      render: (value: boolean, row: any) => (
        <span className="flex items-center">
          {value ? (
            row.is_false_positive ? (
              <XCircle className="w-4 h-4 text-gray-400 mr-1" />
            ) : (
              <CheckCircle className="w-4 h-4 text-green-500 mr-1" />
            )
          ) : (
            <AlertTriangle className="w-4 h-4 text-yellow-500 mr-1" />
          )}
          {value
            ? row.is_false_positive
              ? 'False Positive'
              : 'Confirmed'
            : 'Pending'}
        </span>
      ),
    },
    {
      key: 'created_at',
      header: 'Detected',
      render: (value: string) => new Date(value).toLocaleDateString(),
    },
  ];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Anomaly Detection</h1>
          <p className="mt-2 text-gray-600">
            AI-powered detection of suspicious patterns in government data
          </p>
        </div>
        <button className="btn-primary flex items-center">
          <RefreshCw className="w-4 h-4 mr-2" />
          Run Detection
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <StatCard
          title="Total Alerts"
          value="37"
          subtitle="Last 30 days"
          icon={AlertTriangle}
          color="yellow"
        />
        <StatCard
          title="Pending Review"
          value="23"
          subtitle="Needs attention"
          icon={AlertTriangle}
          color="red"
        />
        <StatCard
          title="Confirmed"
          value="10"
          subtitle="Verified anomalies"
          icon={CheckCircle}
          color="green"
        />
        <StatCard
          title="False Positives"
          value="4"
          subtitle="Dismissed"
          icon={XCircle}
          color="gray"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        <div className="lg:col-span-2 card">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-gray-900">Recent Alerts</h3>
            <div className="flex items-center space-x-2">
              <select
                value={filter.severity}
                onChange={(e) => setFilter({ ...filter, severity: e.target.value })}
                className="px-3 py-1 text-sm border border-gray-300 rounded-lg"
              >
                <option value="">All Severities</option>
                <option value="CRITICAL">Critical</option>
                <option value="HIGH">High</option>
                <option value="MEDIUM">Medium</option>
                <option value="LOW">Low</option>
              </select>
            </div>
          </div>
          <DataTable
            data={mockAlerts}
            columns={alertColumns}
            pageSize={5}
            onRowClick={(row) => setSelectedAlert(row)}
          />
        </div>

        <div className="card">
          <h3 className="font-semibold text-gray-900 mb-4">By Severity</h3>
          <SeverityChart data={mockSeverityData} />
        </div>
      </div>

      {selectedAlert && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl max-w-2xl w-full p-6">
            <div className="flex items-start justify-between mb-4">
              <div>
                <span
                  className={`px-2 py-1 text-xs font-medium rounded-full ${
                    selectedAlert.severity === 'CRITICAL'
                      ? 'bg-red-100 text-red-700'
                      : selectedAlert.severity === 'HIGH'
                      ? 'bg-orange-100 text-orange-700'
                      : selectedAlert.severity === 'MEDIUM'
                      ? 'bg-yellow-100 text-yellow-700'
                      : 'bg-green-100 text-green-700'
                  }`}
                >
                  {selectedAlert.severity}
                </span>
                <h3 className="mt-2 text-xl font-semibold text-gray-900">
                  {selectedAlert.anomaly_type.replace(/_/g, ' ')}
                </h3>
              </div>
              <button
                onClick={() => setSelectedAlert(null)}
                className="text-gray-400 hover:text-gray-600"
              >
                ×
              </button>
            </div>

            <div className="space-y-4">
              <div>
                <h4 className="text-sm font-medium text-gray-500">Description</h4>
                <p className="mt-1 text-gray-900">{selectedAlert.description}</p>
              </div>

              <div>
                <h4 className="text-sm font-medium text-gray-500">AI Explanation</h4>
                <p className="mt-1 text-gray-900">{selectedAlert.ai_explanation}</p>
              </div>

              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <span className="text-gray-500">Entity Type:</span>
                  <span className="ml-2 font-medium">{selectedAlert.entity_type}</span>
                </div>
                <div>
                  <span className="text-gray-500">Detected:</span>
                  <span className="ml-2 font-medium">
                    {new Date(selectedAlert.created_at).toLocaleString()}
                  </span>
                </div>
              </div>

              {!selectedAlert.is_reviewed && (
                <div className="flex space-x-3 pt-4 border-t">
                  <button className="btn-primary flex-1">
                    <CheckCircle className="w-4 h-4 mr-2 inline" />
                    Confirm Anomaly
                  </button>
                  <button className="btn-secondary flex-1">
                    <XCircle className="w-4 h-4 mr-2 inline" />
                    Mark False Positive
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
