import { Login } from "@/components/dashboard";
import { RegionalProvider } from "@/components/regional";

export default function LoginPage() {
  return <RegionalProvider><Login backend /></RegionalProvider>;
}
