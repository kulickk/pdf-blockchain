import { RegistryPanel } from "~~/components/pdf-registry/RegistryPanel";
import { VerifyPdfForm } from "~~/components/pdf-registry/VerifyPdfForm";

export default function VerifyPage() {
  return (
    <RegistryPanel title="Проверка PDF" description="Сверьте полученный файл с записью указанного отправителя.">
      <VerifyPdfForm />
    </RegistryPanel>
  );
}
