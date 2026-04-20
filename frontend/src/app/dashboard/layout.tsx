import { AuthGuard } from "@/components/AuthGuard";
import { Sidebar } from "@/components/Sidebar";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <AuthGuard>
      <Sidebar />
      <main className="min-h-screen lg:ml-64 pt-14 lg:pt-0">{children}</main>
    </AuthGuard>
  );
}
