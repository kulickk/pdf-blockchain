import type { ReactNode } from "react";

export function RegistryPanel({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <section className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-8 sm:py-12">
      <h1 className="text-3xl font-semibold sm:text-4xl">{title}</h1>
      <p className="mb-6 text-base-content/80">{description}</p>
      <div className="card border border-base-300 bg-base-100 shadow-sm">
        <div className="card-body">{children}</div>
      </div>
    </section>
  );
}

export function DigestValue({ digest }: { digest: string }) {
  return (
    <div className="grid gap-1">
      <span className="text-sm font-semibold">Хеш SHA-256</span>
      <code className="break-all rounded-box bg-base-200 p-3 text-sm">{digest}</code>
    </div>
  );
}
