'use client';

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';

interface SpendingChartProps {
  data: Array<{
    period: string;
    total_amount: number;
    transaction_count: number;
  }>;
}

export function SpendingChart({ data }: SpendingChartProps) {
  const formatCurrency = (value: number) => {
    if (value >= 1e9) return `₦${(value / 1e9).toFixed(1)}B`;
    if (value >= 1e6) return `₦${(value / 1e6).toFixed(1)}M`;
    if (value >= 1e3) return `₦${(value / 1e3).toFixed(1)}K`;
    return `₦${value}`;
  };

  return (
    <div className="h-80">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
          <XAxis
            dataKey="period"
            tick={{ fontSize: 12 }}
            tickLine={false}
          />
          <YAxis
            tickFormatter={formatCurrency}
            tick={{ fontSize: 12 }}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            formatter={(value: number) => [formatCurrency(value), 'Amount']}
            contentStyle={{
              backgroundColor: 'white',
              border: '1px solid #e5e7eb',
              borderRadius: '8px',
            }}
          />
          <Legend />
          <Line
            type="monotone"
            dataKey="total_amount"
            name="Spending"
            stroke="#16a34a"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 6 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
