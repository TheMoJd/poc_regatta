# Regatta — Frontend

Next.js 14 + TypeScript + Tailwind CSS frontend for the Regatta Financial Audit platform.

## Quick Start

```bash
# 1. Install dependencies
npm install

# 2. Start the dev server
npm run dev
```

Open `http://localhost:3000`. Make sure the backend API is running on `http://localhost:8000`.

## Project Structure

```
src/
├── app/                          # Next.js App Router
│   ├── layout.tsx                # Root layout + global styles
│   ├── providers.tsx             # React Query + Toaster
│   ├── page.tsx                  # Redirect to /dashboard
│   ├── login/page.tsx            # Login page
│   ├── register/page.tsx         # Register page
│   ├── settings/page.tsx         # Organization + profile settings
│   └── dashboard/
│       ├── layout.tsx            # Sidebar + AuthGuard
│       ├── page.tsx              # Document list + upload dropzone
│       ├── documents/[id]/page.tsx  # Document detail + audit history
│       └── audits/[id]/page.tsx     # Audit progress + results
├── components/
│   ├── AuthGuard.tsx             # JWT auth check + redirect
│   ├── Sidebar.tsx               # Navigation sidebar
│   └── UploadDropzone.tsx        # Drag-and-drop PDF upload
└── lib/
    ├── api.ts                    # Axios client + all API calls
    ├── store.ts                  # Zustand auth store
    └── utils.ts                  # cn(), formatBytes(), formatDate()
```

## Tech Stack

- **Next.js 14** — App Router, server/client components
- **TypeScript** — Type safety
- **Tailwind CSS** — Utility-first styling
- **TanStack Query** — Server state management + polling
- **Zustand** — Client state (auth)
- **Axios** — HTTP client with JWT interceptor
- **Framer Motion** — Animations
- **Lucide React** — Icons
- **Sonner** — Toast notifications
- **React Dropzone** — File upload

## Environment Variables

Create `.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Pages

| Route | Description |
|-------|-------------|
| `/login` | Split-screen login with branding |
| `/register` | Account + organization creation |
| `/dashboard` | Document list + drag-and-drop upload |
| `/dashboard/documents/[id]` | Document detail + audit history |
| `/dashboard/audits/[id]` | Live progress → audit results |
| `/settings` | Organization + profile info |
