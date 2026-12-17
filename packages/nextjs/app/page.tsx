import { RegisterPdfForm } from "~~/components/pdf-registry/RegisterPdfForm";
import { RegistryPanel } from "~~/components/pdf-registry/RegistryPanel";

export default function RegisterPage() {
  return (
    <RegistryPanel title="Регистрация PDF" description="Зафиксируйте версию документа от имени своего кошелька.">
      <RegisterPdfForm />
    </RegistryPanel>
  );
}
