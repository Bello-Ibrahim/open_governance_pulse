'use client';

import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Legend,
  Tooltip,
} from 'recharts';

interface BudgetPieChartProps {
  data: Record<string, { allocated: number; spent: number }>;
}

const COLORS = [
  '#16a34a', '#2563eb', '#dc2626', '#ca8a04', '#9333ea',
  '#0891b2', '#be185d', '#ea580c', '#4f46e5', '#059669',
];

export function BudgetPieChart({ data }: BudgetPieChartProps) {
  const chartData = Object.entries(data).map(([sector, values]) => ({
    name: sector,
    value: values.allocated,
    spent: values.spent,
  }));

  const formatCurrency = (value: number) => {
    if (value >= 1e9) return `₦${(value / 1e9).toFixed(1)}B`;
    if (value >= 1e6) return `₦${(value / 1e6).toFixed(1)}M`;
    return `₦${value.toLocaleString()}`;
  };

  return (
    <div className="h-80">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={chartData}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="50%"
            outerRadius={100}
            label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
            labelLine={false}
          >
            {chartData.map((entry, index) => (
              <Cell key={entry.name} fill={COLORS[index % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip
            formatter={(value: number) => formatCurrency(value)}
            contentStyle={{
              backgroundColor: 'white',
              border: '1px solid #e5e7eb',
              borderRadius: '8px',
            }}
          />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
