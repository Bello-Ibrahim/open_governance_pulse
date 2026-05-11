'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Wallet, TrendingUp, Building, FileText, Filter } from 'lucide-react';
import { StatCard } from '@/components/ui/StatCard';
import { SpendingChart } from '@/components/charts/SpendingChart';
import { BudgetPieChart } from '@/components/charts/BudgetPieChart';
import { DataTable } from '@/components/ui/DataTable';

const mockSpendingTrends = [
  { period: 'Jan', total_amount: 1800000000000, transaction_count: 2341 },
  { period: 'Feb', total_amount: 1650000000000, transaction_count: 2156 },
  { period: 'Mar', total_amount: 2100000000000, transaction_count: 2789 },
  { period: 'Apr', total_amount: 1950000000000, transaction_count: 2445 },
  { period: 'May', total_amount: 2300000000000, transaction_count: 2890 },
  { period: 'Jun', total_amount: 2150000000000, transaction_count: 2678 },
];

const mockBudgetBySector = {
  HEALTH: { allocated: 2800000000000, spent: 2100000000000 },
  EDUCATION: { allocated: 3200000000000, spent: 2800000000000 },
  INFRASTRUCTURE: { allocated: 4500000000000, spent: 3200000000000 },
  DEFENSE: { allocated: 2900000000000, spent: 2700000000000 },
  AGRICULTURE: { allocated: 1800000000000, spent: 1400000000000 },
  OTHER: { allocated: 6600000000000, spent: 5100000000000 },
};

const mockProcurements = [
  {
    id: '1',
    tender_number: 'FGN/WORKS/2024/001',
    title: 'Lagos-Calabar Coastal Highway Phase 2',
    ministry_code: 'WORKS',
    contract_value: 450000000000,
    status: 'AWARDED',
    bidders_count: 5,
  },
  {
    id: '2',
    tender_number: 'FGN/HEALTH/2024/012',
    title: 'Medical Equipment Supply for Teaching Hospitals',
    ministry_code: 'HEALTH',
    contract_value: 85000000000,
    status: 'EVALUATION',
    bidders_count: 8,
  },
  {
    id: '3',
    tender_number: 'FGN/EDUC/2024/005',
    title: 'School Renovation Program - North East',
    ministry_code: 'EDUCATION',
    contract_value: 120000000000,
    status: 'OPEN',
    bidders_count: 12,
  },
];

export default function BudgetPage() {
  const [fiscalYear, setFiscalYear] = useState(2024);

  const formatCurrency = (value: number) => {
    if (value >= 1e12) return `₦${(value / 1e12).toFixed(1)}T`;
    if (value >= 1e9) return `₦${(value / 1e9).toFixed(1)}B`;
    if (value >= 1e6) return `₦${(value / 1e6).toFixed(1)}M`;
    return `₦${value.toLocaleString()}`;
  };

  const procurementColumns = [
    { key: 'tender_number', header: 'Tender #' },
    { key: 'title', header: 'Title', className: 'max-w-xs truncate' },
    { key: 'ministry_code', header: 'Ministry' },
    {
      key: 'contract_value',
      header: 'Value',
      render: (value: number) => formatCurrency(value),
    },
    {
      key: 'status',
      header: 'Status',
      render: (value: string) => (
        <span
          className={`px-2 py-1 text-xs font-medium rounded-full ${
            value === 'AWARDED'
              ? 'bg-green-100 text-green-700'
              : value === 'EVALUATION'
              ? 'bg-yellow-100 text-yellow-700'
              : 'bg-blue-100 text-blue-700'
          }`}
        >
          {value}
        </span>
      ),
    },
    { key: 'bidders_count', header: 'Bidders' },
  ];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Budget & Spending</h1>
          <p className="mt-2 text-gray-600">
            Track government budget allocations and expenditure
          </p>
        </div>
        <div className="flex items-center space-x-4">
          <select
            value={fiscalYear}
            onChange={(e) => setFiscalYear(Number(e.target.value))}
            className="px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500"
          >
            <option value={2024}>FY 2024</option>
            <option value={2023}>FY 2023</option>
            <option value={2022}>FY 2022</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <StatCard
          title="Total Allocated"
          value="₦21.8T"
          subtitle="FY 2024 Budget"
          icon={Wallet}
          color="green"
        />
        <StatCard
          title="Total Spent"
          value="₦17.3T"
          subtitle="79.4% utilization"
          icon={TrendingUp}
          color="blue"
        />
        <StatCard
          title="Active Tenders"
          value="156"
          subtitle="Open for bidding"
          icon={FileText}
          color="yellow"
        />
        <StatCard
          title="Registered Vendors"
          value="12,450"
          subtitle="Active contractors"
          icon={Building}
          color="gray"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <div className="card">
          <h3 className="font-semibold text-gray-900 mb-4">Spending Trends</h3>
          <SpendingChart data={mockSpendingTrends} />
        </div>
        <div className="card">
          <h3 className="font-semibold text-gray-900 mb-4">Budget by Sector</h3>
          <BudgetPieChart data={mockBudgetBySector} />
        </div>
      </div>

      <div className="card mb-8">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-gray-900">Recent Procurements</h3>
          <Link
            href="/budget/procurement"
            className="text-sm text-primary-600 hover:text-primary-700"
          >
            View all
          </Link>
        </div>
        <DataTable
          data={mockProcurements}
          columns={procurementColumns}
          pageSize={5}
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Link
          href="/budget/ministries"
          className="card hover:shadow-lg transition-shadow"
        >
          <h4 className="font-semibold text-gray-900">By Ministry</h4>
          <p className="mt-2 text-sm text-gray-600">
            View budget breakdown by ministry and department
          </p>
        </Link>
        <Link
          href="/budget/procurement"
          className="card hover:shadow-lg transition-shadow"
        >
          <h4 className="font-semibold text-gray-900">Procurement</h4>
          <p className="mt-2 text-sm text-gray-600">
            Track tenders, contracts, and awards
          </p>
        </Link>
        <Link
          href="/budget/vendors"
          className="card hover:shadow-lg transition-shadow"
        >
          <h4 className="font-semibold text-gray-900">Vendors</h4>
          <p className="mt-2 text-sm text-gray-600">
            Government contractor directory and performance
          </p>
        </Link>
      </div>
    </div>
  );
}
