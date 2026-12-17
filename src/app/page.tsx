import { redirect } from "next/navigation";

export default function Home() {
  redirect(process.env.NEXT_PUBLIC_DEMO_ACCESS === "false" ? "/login" : "/demo");
}
