import { AdminDashboard } from '@/components/admin';
import { ProtectedRoute } from '@/components/auth';

interface AdminPageProps {
  params: Promise<{
    organization_id: string;
  }>;
}

export default async function AdminPage({ params }: AdminPageProps) {
  const { organization_id } = await params;

  return (
    <ProtectedRoute
      requiredOrgId={organization_id}
      allowedRoles={['admin', 'employee', 'owner']}
    >
      <div className="h-screen overflow-hidden bg-background">
        <AdminDashboard />
      </div>
    </ProtectedRoute>
  );
}
