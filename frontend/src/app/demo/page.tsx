import { Dashboard } from "@/components/dashboard";

export default function DemoPage() {
  return <Dashboard preview={process.env.NEXT_PUBLIC_DEMO_ACCESS !== "false"} />;
}
