'use client';

import { useState } from 'react';
import { Database, Download, Search, FileText, ArrowRight } from 'lucide-react';
import { DataTable } from '@/components/ui/DataTable';

const mockDatasets = [
  {
    id: 'budgets',
    name: 'Government Budgets',
    description: 'Annual budget allocations and spending by ministry and sector',
    category: 'Executive',
    row_count: 1234,
    update_frequency: 'Monthly',
  },
  {
    id: 'procurements',
    name: 'Public Procurements',
    description: 'Government tenders and contract awards',
    category: 'Executive',
    row_count: 5823,
    update_frequency: 'Daily',
  },
  {
    id: 'vendors',
    name: 'Government Vendors',
    description: 'Registered vendors and contractors',
    category: 'Executive',
    row_count: 12450,
    update_frequency: 'Weekly',
  },
  {
    id: 'bills',
    name: 'Legislative Bills',
    description: 'Bills introduced in parliament with status tracking',
    category: 'Legislative',
    row_count: 847,
    update_frequency: 'Daily',
  },
  {
    id: 'members',
    name: 'Members of Parliament',
    description: 'Directory of parliamentarians with attendance and voting records',
    category: 'Legislative',
    row_count: 469,
    update_frequency: 'Weekly',
  },
  {
    id: 'courts',
    name: 'Court Directory',
    description: 'Courts with jurisdiction and performance metrics',
    category: 'Judicial',
    row_count: 892,
    update_frequency: 'Monthly',
  },
  {
    id: 'cases',
    name: 'Court Cases',
    description: 'Case filings and status (anonymized)',
    category: 'Judicial',
    row_count: 45231,
    update_frequency: 'Daily',
  },
  {
    id: 'anomalies',
    name: 'Detected Anomalies',
    description: 'AI-detected anomalies in government data',
    category: 'Analytics',
    row_count: 156,
    update_frequency: 'Hourly',
  },
];

export default function DataPage() {
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedDataset, setSelectedDataset] = useState<any>(null);

  const categories = [...new Set(mockDatasets.map((d) => d.category))];

  const filteredDatasets = mockDatasets.filter((d) => {
    const matchesSearch =
      d.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      d.description.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesCategory = !selectedCategory || d.category === selectedCategory;
    return matchesSearch && matchesCategory;
  });

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">Open Data Portal</h1>
        <p className="mt-2 text-gray-600">
          Access government data for research, journalism, and civic technology
        </p>
      </div>

      <div className="card mb-8">
        <div className="flex flex-col md:flex-row gap-4">
          <div className="flex-1 relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-5 h-5 text-gray-400" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search datasets..."
              className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
            />
          </div>
          <select
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
            className="px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
          >
            <option value="">All Categories</option>
            {categories.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-8">
        {filteredDatasets.map((dataset) => (
          <div
            key={dataset.id}
            className="card hover:shadow-lg transition-shadow cursor-pointer"
            onClick={() => setSelectedDataset(dataset)}
          >
            <div className="flex items-start justify-between">
              <div className="flex-1">
                <span className="px-2 py-1 text-xs font-medium bg-gray-100 text-gray-600 rounded-full">
                  {dataset.category}
                </span>
                <h3 className="mt-2 font-semibold text-gray-900">{dataset.name}</h3>
                <p className="mt-1 text-sm text-gray-600 line-clamp-2">
                  {dataset.description}
                </p>
                <div className="mt-3 flex items-center text-sm text-gray-500">
                  <Database className="w-4 h-4 mr-1" />
                  {dataset.row_count.toLocaleString()} records
                  <span className="mx-2">•</span>
                  {dataset.update_frequency}
                </div>
              </div>
              <ArrowRight className="w-5 h-5 text-gray-400" />
            </div>
          </div>
        ))}
      </div>

      <div className="card">
        <h3 className="font-semibold text-gray-900 mb-4">API Access</h3>
        <p className="text-gray-600 mb-4">
          Access our datasets programmatically through our REST API.
          Get an API key to increase your rate limits.
        </p>
        <div className="bg-gray-900 rounded-lg p-4 text-sm font-mono text-green-400 overflow-x-auto">
          <p className="text-gray-400"># Example: Get budget data</p>
          <p>curl -X GET "https://api.opengovpulse.ng/v1/datasets/budgets/download?format=json" \</p>
          <p className="pl-4">-H "X-API-Key: your_api_key"</p>
        </div>
        <div className="mt-4 flex space-x-4">
          <a href="/data/api" className="btn-primary">
            <FileText className="w-4 h-4 mr-2 inline" />
            API Documentation
          </a>
          <a href="/data/api-key" className="btn-secondary">
            Get API Key
          </a>
        </div>
      </div>

      {selectedDataset && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl max-w-2xl w-full p-6">
            <div className="flex items-start justify-between mb-4">
              <div>
                <span className="px-2 py-1 text-xs font-medium bg-gray-100 text-gray-600 rounded-full">
                  {selectedDataset.category}
                </span>
                <h3 className="mt-2 text-xl font-semibold text-gray-900">
                  {selectedDataset.name}
                </h3>
              </div>
              <button
                onClick={() => setSelectedDataset(null)}
                className="text-gray-400 hover:text-gray-600 text-2xl"
              >
                ×
              </button>
            </div>

            <p className="text-gray-600 mb-4">{selectedDataset.description}</p>

            <div className="grid grid-cols-2 gap-4 mb-6 text-sm">
              <div>
                <span className="text-gray-500">Records:</span>
                <span className="ml-2 font-medium">
                  {selectedDataset.row_count.toLocaleString()}
                </span>
              </div>
              <div>
                <span className="text-gray-500">Update Frequency:</span>
                <span className="ml-2 font-medium">
                  {selectedDataset.update_frequency}
                </span>
              </div>
            </div>

            <div className="border-t pt-4">
              <h4 className="font-medium text-gray-900 mb-3">Download</h4>
              <div className="flex space-x-3">
                <button className="btn-primary flex items-center">
                  <Download className="w-4 h-4 mr-2" />
                  CSV
                </button>
                <button className="btn-secondary flex items-center">
                  <Download className="w-4 h-4 mr-2" />
                  JSON
                </button>
                <button className="btn-secondary flex items-center">
                  <Download className="w-4 h-4 mr-2" />
                  Parquet
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
