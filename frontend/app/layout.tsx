import "./globals.css";
import type { Metadata } from "next";
import {
  Activity,
  Archive,
  Bot,
  Database,
  FlaskConical,
  Gauge,
  GitBranch,
  Home,
  KeyRound,
  LayoutTemplate,
  PackagePlus,
  PlayCircle,
  Settings,
  UploadCloud,
  WalletCards
} from "lucide-react";
import Link from "next/link";

export const metadata: Metadata = {
  title: "UIAP",
  description: "Universal Information Acquisition Platform"
};

const normalNav = [
  { href: "/", label: "首页", icon: Home },
  { href: "/templates", label: "模板", icon: LayoutTemplate },
  { href: "/source-catalog", label: "源目录", icon: Archive },
  { href: "/runs", label: "历史", icon: PlayCircle },
  { href: "/outputs", label: "输出", icon: UploadCloud }
];

const developerNav = [
  { href: "/providers", label: "Providers", icon: Database },
  { href: "/providers/new", label: "Add Provider", icon: PackagePlus },
  { href: "/routing", label: "Routing", icon: GitBranch },
  { href: "/developer/decision-policy", label: "Decision Policy", icon: Gauge },
  { href: "/developer/advanced-acquire", label: "Advanced Acquire", icon: Bot },
  { href: "/developer/browser-authorization", label: "Browser Authorization", icon: KeyRound },
  { href: "/developer/cost-quota", label: "Cost & Quota", icon: WalletCards },
  { href: "/developer/testing/fake-providers", label: "Fake Providers", icon: FlaskConical },
  { href: "/settings", label: "Settings", icon: Settings }
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>
        <div className="shell">
          <nav className="nav" aria-label="Primary">
            <div className="brand">
              <Activity size={20} /> UIAP
            </div>
            <div className="nav-section">常用</div>
            {normalNav.map((item) => {
              const Icon = item.icon;
              return (
                <Link href={item.href} key={item.href}>
                  <Icon size={18} /> {item.label}
                </Link>
              );
            })}
            <div className="nav-section">Developer</div>
            {developerNav.map((item) => {
              const Icon = item.icon;
              return (
                <Link href={item.href} key={item.href}>
                  <Icon size={18} /> {item.label}
                </Link>
              );
            })}
          </nav>
          <main className="main">{children}</main>
        </div>
      </body>
    </html>
  );
}
