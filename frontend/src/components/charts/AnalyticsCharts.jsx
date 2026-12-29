import {
  ArcElement,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  Tooltip,
} from 'chart.js';
import { Bar, Doughnut, Line } from 'react-chartjs-2';
import { CATEGORY_COLORS } from '../../utils/constants';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Filler,
  Tooltip,
  Legend
);

export function ComplaintsTrendChart({ trends }) {
  const labels = trends?.labels || [];
  const data = {
    labels,
    datasets: [
      {
        label: 'Complaints Filed',
        data: trends?.filed || [],
        borderColor: '#2563EB',
        backgroundColor: 'rgba(37, 99, 235, 0.10)',
        fill: true,
        tension: 0.35,
        pointRadius: 4,
        pointBackgroundColor: '#2563EB',
      },
      {
        label: 'Resolved',
        data: trends?.resolved || [],
        borderColor: '#0D9488',
        backgroundColor: 'rgba(13, 148, 136, 0.08)',
        fill: true,
        tension: 0.35,
        pointRadius: 4,
        pointBackgroundColor: '#0D9488',
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { position: 'top', labels: { usePointStyle: true, font: { family: 'Inter', size: 12 } } },
      tooltip: { mode: 'index', intersect: false },
    },
    scales: {
      y: { beginAtZero: true, ticks: { precision: 0 } },
      x: { grid: { display: false } },
    },
  };

  return (
    <div className="relative w-full h-64 min-w-0">
      <Line data={data} options={options} />
    </div>
  );
}

export function CategoryDoughnutChart({ categories }) {
  const rows = categories || [];
  if (rows.length === 0) {
    return <div className="h-64 flex items-center justify-center text-sm text-slate-400">No complaint categories yet</div>;
  }

  const data = {
    labels: rows.map((r) => r.category),
    datasets: [
      {
        data: rows.map((r) => r.count),
        backgroundColor: rows.map((r, idx) => CATEGORY_COLORS[r.category] || ['#0D9488', '#2563EB', '#7C3AED', '#F59E0B'][idx % 4]),
        borderWidth: 2,
        borderColor: '#FFFFFF',
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    cutout: '62%',
    plugins: {
      legend: { position: 'bottom', labels: { usePointStyle: true, boxWidth: 10, font: { family: 'Inter', size: 11 } } },
    },
  };

  return (
    <div className="relative w-full h-64 min-w-0">
      <Doughnut data={data} options={options} />
    </div>
  );
}

export function DepartmentBarChart({ departments }) {
  const rows = departments || [];
  if (rows.length === 0) {
    return <div className="h-64 flex items-center justify-center text-sm text-slate-400">No department data yet</div>;
  }

  const data = {
    labels: rows.map((d) => d.name.replace(' Department', '')),
    datasets: [
      {
        label: 'Active',
        data: rows.map((d) => d.active),
        backgroundColor: '#7C3AED',
        borderRadius: 6,
      },
      {
        label: 'Resolved',
        data: rows.map((d) => d.resolved),
        backgroundColor: '#0D9488',
        borderRadius: 6,
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { position: 'top', labels: { usePointStyle: true, font: { family: 'Inter', size: 12 } } },
    },
    scales: {
      y: { beginAtZero: true, ticks: { precision: 0 } },
      x: { grid: { display: false } },
    },
  };

  return (
    <div className="relative w-full h-64 min-w-0">
      <Bar data={data} options={options} />
    </div>
  );
}
