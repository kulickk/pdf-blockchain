import { SwitchTheme } from "~~/components/SwitchTheme";

export function Footer() {
  return (
    <footer className="border-t border-base-300 bg-base-100">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3 sm:px-8">
        <span className="text-sm text-base-content/80">Локальная сеть Hardhat</span>
        <SwitchTheme />
      </div>
    </footer>
  );
}
