'use client';

import Link from 'next/link';
import {
  Wallet,
  Scale,
  Gavel,
  Users,
  AlertTriangle,
  TrendingUp,
  FileText,
  Building,
  ArrowRight,
} from 'lucide-react';
import { StatCard } from '@/components/ui/StatCard';

export default function HomePage() {
  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">
          Government Transparency Dashboard
        </h1>
        <p className="mt-2 text-gray-600">
          Real-time visibility into government operations across all arms
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <StatCard
          title="Total Budget (FY2024)"
          value="₦21.8T"
          subtitle="Allocated across ministries"
          icon={Wallet}
          color="green"
        />
        <StatCard
          title="Active Bills"
          value="127"
          subtitle="In legislative process"
          icon={FileText}
          color="blue"
        />
        <StatCard
          title="Pending Cases"
          value="45,231"
          subtitle="Across all courts"
          icon={Gavel}
          color="yellow"
        />
        <StatCard
          title="Anomalies Detected"
          value="23"
          subtitle="Requires review"
          icon={AlertTriangle}
          color="red"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        <Link
          href="/budget"
          className="card hover:shadow-lg transition-shadow group"
        >
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center space-x-2">
                <div className="p-2 bg-green-100 rounded-lg">
                  <Wallet className="w-5 h-5 text-green-600" />
                </div>
                <h3 className="font-semibold text-gray-900">Executive Arm</h3>
              </div>
              <p className="mt-3 text-sm text-gray-600">
                Track budget allocations, spending, and procurement across all ministries
              </p>
              <ul className="mt-4 space-y-1 text-sm text-gray-500">
                <li>Budget tracking by sector</li>
                <li>Procurement monitoring</li>
                <li>Vendor performance</li>
              </ul>
            </div>
            <ArrowRight className="w-5 h-5 text-gray-400 group-hover:text-primary-600 transition-colors" />
          </div>
        </Link>

        <Link
          href="/legislative"
          className="card hover:shadow-lg transition-shadow group"
        >
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center space-x-2">
                <div className="p-2 bg-blue-100 rounded-lg">
                  <Scale className="w-5 h-5 text-blue-600" />
                </div>
                <h3 className="font-semibold text-gray-900">Legislative Arm</h3>
              </div>
              <p className="mt-3 text-sm text-gray-600">
                Follow bills through parliament and track MP voting records
              </p>
              <ul className="mt-4 space-y-1 text-sm text-gray-500">
                <li>Bill lifecycle tracking</li>
                <li>MP profiles & attendance</li>
                <li>Voting analytics</li>
              </ul>
            </div>
            <ArrowRight className="w-5 h-5 text-gray-400 group-hover:text-primary-600 transition-colors" />
          </div>
        </Link>

        <Link
          href="/judicial"
          className="card hover:shadow-lg transition-shadow group"
        >
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center space-x-2">
                <div className="p-2 bg-yellow-100 rounded-lg">
                  <Gavel className="w-5 h-5 text-yellow-600" />
                </div>
                <h3 className="font-semibold text-gray-900">Judicial Arm</h3>
              </div>
              <p className="mt-3 text-sm text-gray-600">
                Monitor court performance and track case disposals
              </p>
              <ul className="mt-4 space-y-1 text-sm text-gray-500">
                <li>Court directory</li>
                <li>Case tracking</li>
                <li>Performance metrics</li>
              </ul>
            </div>
            <ArrowRight className="w-5 h-5 text-gray-400 group-hover:text-primary-600 transition-colors" />
          </div>
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <div className="card">
          <h3 className="font-semibold text-gray-900 mb-4">Recent Anomalies</h3>
          <div className="space-y-3">
            {[
              { type: 'Single Bidder Contract', severity: 'HIGH', ministry: 'Works' },
              { type: 'Value Overrun', severity: 'MEDIUM', ministry: 'Health' },
              { type: 'Repeat Vendor', severity: 'LOW', ministry: 'Education' },
            ].map((anomaly, i) => (
              <div
                key={i}
                className="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
              >
                <div>
                  <p className="font-medium text-gray-900">{anomaly.type}</p>
                  <p className="text-sm text-gray-500">Ministry of {anomaly.ministry}</p>
                </div>
                <span
                  className={`px-2 py-1 text-xs font-medium rounded-full ${
                    anomaly.severity === 'HIGH'
                      ? 'bg-red-100 text-red-700'
                      : anomaly.severity === 'MEDIUM'
                      ? 'bg-yellow-100 text-yellow-700'
                      : 'bg-green-100 text-green-700'
                  }`}
                >
                  {anomaly.severity}
                </span>
              </div>
            ))}
          </div>
          <Link
            href="/anomalies"
            className="mt-4 inline-flex items-center text-sm text-primary-600 hover:text-primary-700"
          >
            View all anomalies
            <ArrowRight className="ml-1 w-4 h-4" />
          </Link>
        </div>

        <div className="card">
          <h3 className="font-semibold text-gray-900 mb-4">Citizen Engagement</h3>
          <div className="grid grid-cols-2 gap-4 mb-4">
            <div className="text-center p-4 bg-gray-50 rounded-lg">
              <p className="text-2xl font-bold text-gray-900">1,234</p>
              <p className="text-sm text-gray-500">Grievances This Month</p>
            </div>
            <div className="text-center p-4 bg-gray-50 rounded-lg">
              <p className="text-2xl font-bold text-gray-900">78%</p>
              <p className="text-sm text-gray-500">Resolution Rate</p>
            </div>
          </div>
          <div className="flex space-x-4">
            <Link
              href="/citizen/grievances"
              className="btn-primary flex-1 text-center"
            >
              Submit Grievance
            </Link>
            <Link
              href="/citizen/feedback"
              className="btn-secondary flex-1 text-center"
            >
              Give Feedback
            </Link>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-gray-900">Open Data Portal</h3>
          <Link
            href="/data"
            className="text-sm text-primary-600 hover:text-primary-700"
          >
            Browse all datasets
          </Link>
        </div>
        <p className="text-gray-600 mb-4">
          Access government data for research, journalism, and civic technology projects.
        </p>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            { name: 'Budgets', icon: Wallet, count: '1.2K records' },
            { name: 'Procurements', icon: Building, count: '5.8K records' },
            { name: 'Bills', icon: FileText, count: '847 records' },
            { name: 'Court Cases', icon: Gavel, count: '45K records' },
          ].map((dataset) => (
            <div
              key={dataset.name}
              className="p-4 bg-gray-50 rounded-lg text-center"
            >
              <dataset.icon className="w-6 h-6 text-gray-400 mx-auto mb-2" />
              <p className="font-medium text-gray-900">{dataset.name}</p>
              <p className="text-xs text-gray-500">{dataset.count}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
