# Redline AI — Frontend

Next.js 14 (App Router) + TypeScript + Tailwind CSS. Interface web de la plateforme d'audit financier.

## Quick Start (dev local)

```bash
npm install
npm run dev
```

Ouvre `http://localhost:3000`. Le backend doit tourner sur `http://localhost:8000`.

## Structure

```
src/
├── app/                              # Next.js App Router
│   ├── layout.tsx                    # Root layout + fonts + providers
│   ├── providers.tsx                 # TanStack Query + Sonner toaster
│   ├── page.tsx                      # Redirect → /dashboard
│   ├── login/page.tsx                # Page de connexion
│   ├── register/page.tsx             # Création compte + organisation
│   ├── settings/page.tsx             # Profil + organisation
│   └── dashboard/
│       ├── layout.tsx                # Sidebar + AuthGuard
│       ├── page.tsx                  # Liste documents + upload
│       ├── documents/[id]/page.tsx   # Détail document + historique audits
│       └── audits/[id]/page.tsx      # Progression live → résultats
├── components/
│   ├── AuthGuard.tsx                 # Vérifie JWT, redirige si non auth
│   ├── Sidebar.tsx                   # Navigation
│   └── UploadDropzone.tsx            # Drag-and-drop PDF
└── lib/
    ├── api.ts                        # Client Axios + tous les appels API
    ├── store.ts                      # Store Zustand (auth)
    └── utils.ts                      # cn(), formatBytes(), formatDate()
```

## Stack

- **Next.js 14** — App Router, Server + Client Components
- **TypeScript** — typage strict
- **Tailwind CSS** — utility-first + tokens couleur custom
- **TanStack Query** — server state + polling audits
- **Zustand** — client state (JWT, user)
- **Axios** — HTTP + interceptor JWT + auto-refresh
- **Framer Motion** — animations
- **Lucide React** — icônes
- **Sonner** — toast notifications
- **React Dropzone** — upload fichiers

## Variables d'environnement

Fichier `.env.local` :

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

En prod, cette variable est passée **au build Docker** (ARG dans le Dockerfile) car Next.js inline les `NEXT_PUBLIC_*` dans le bundle client à la compilation.

## Pages

| Route | Description |
|-------|-------------|
| `/login` | Login split-screen avec branding |
| `/register` | Création compte + organisation |
| `/dashboard` | Liste documents + dropzone upload |
| `/dashboard/documents/[id]` | Détail doc + historique audits |
| `/dashboard/audits/[id]` | Progression temps réel → résultats complets |
| `/settings` | Profil utilisateur + organisation |

## Build production

```bash
npm run build           # Build Next.js (output: standalone)
npm run start           # Lance le serveur de prod
```

Le Docker build (`frontend/Dockerfile`) utilise un multi-stage (deps → builder → runner) pour une image finale ~200 MB.
