import "./globals.css";
import type { Metadata } from "next";
import { Activity, Database, FlaskConical, GitBranch, Home, PackagePlus, PlayCircle, Settings, UploadCloud } from "lucide-react";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Universal Acquisition Agent",
  description: "Reusable acquisition provider platform"
};

const navItems = [
  { href: "/", label: "首页采集", icon: Home },
  { href: "/providers", label: "Provider 健康", icon: Database },
  { href: "/providers/new", label: "新增 Provider", icon: PackagePlus },
  { href: "/routing", label: "路由配置", icon: GitBranch },
  { href: "/runs", label: "历史任务", icon: PlayCircle },
  { href: "/outputs", label: "导出结果", icon: UploadCloud },
  { href: "/developer/testing/fake-providers", label: "开发测试 Fake", icon: FlaskConical },
  { href: "/settings", label: "设置", icon: Settings }
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>
        <div className="shell">
          <nav className="nav" aria-label="Primary">
            <div className="brand">
              <Activity size={20} /> Universal Acquisition Agent
            </div>
            {navItems.map((item) => {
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
