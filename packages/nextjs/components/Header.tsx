"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { FaucetButton, RainbowKitCustomConnectButton } from "~~/components/scaffold-eth";

const menuLinks = [
  { href: "/", label: "Регистрация" },
  { href: "/verify", label: "Проверка" },
];

export function Header() {
  const pathname = usePathname();

  return (
    <header className="border-b border-base-300 bg-base-100">
      <div className="navbar mx-auto max-w-5xl flex-wrap gap-2 px-4 sm:px-8">
        <Link href="/" className="font-semibold">
          Реестр PDF
        </Link>
        <div className="ml-auto flex items-center gap-2 sm:order-last">
          <RainbowKitCustomConnectButton />
          <FaucetButton />
        </div>
        <nav className="w-full sm:w-auto" aria-label="Разделы реестра">
          <ul className="menu menu-horizontal gap-1">
            {menuLinks.map(({ href, label }) => (
              <li key={href}>
                <Link
                  href={href}
                  aria-current={pathname === href ? "page" : undefined}
                  className={pathname === href ? "menu-active" : undefined}
                >
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </header>
  );
}
