import type { Metadata } from 'next';
import './globals.css';
export const metadata: Metadata = { title: 'Precedent — Citation audit', description: 'Evidence-first legal citation research.' };
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
