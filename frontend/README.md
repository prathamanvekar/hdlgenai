# Welcome to your Lovable project

## Project info

**URL**: https://lovable.dev/projects/c97769ff-57f2-4a03-877a-f7def091c308

## How can I edit this code?

There are several ways of editing your application.

**Use Lovable**

Simply visit the [Lovable Project](https://lovable.dev/projects/c97769ff-57f2-4a03-877a-f7def091c308) and start prompting.

Changes made via Lovable will be committed automatically to this repo.

**Use your preferred IDE**

If you want to work locally using your own IDE, you can clone this repo and push changes. Pushed changes will also be reflected in Lovable.

The only requirement is having Node.js & npm installed - [install with nvm](https://github.com/nvm-sh/nvm#installing-and-updating)

Follow these steps:

```sh
# Step 1: Clone the repository using the project's Git URL.
git clone <YOUR_GIT_URL>

# Step 2: Navigate to the project directory.
cd <YOUR_PROJECT_NAME>

# Step 3: Install the necessary dependencies.
npm i

# Step 4: Start the development server with auto-reloading and an instant preview.
npm run dev
```

**Edit a file directly in GitHub**

- Navigate to the desired file(s).
- Click the "Edit" button (pencil icon) at the top right of the file view.
- Make your changes and commit the changes.

**Use GitHub Codespaces**

- Navigate to the main page of your repository.
- Click on the "Code" button (green button) near the top right.
- Select the "Codespaces" tab.
- Click on "New codespace" to launch a new Codespace environment.
- Edit files directly within the Codespace and commit and push your changes once you're done.

## What technologies are used for this project?

This project is built with:

- Vite
- TypeScript
- React
- shadcn-ui
- Tailwind CSS

## Backend integration (no Supabase required)

During development, API calls are proxied to the FastAPI backend.

- Backend dev server: `uvicorn backend.main:app --reload --port 8000`
- Frontend dev server: `npm run dev` (defaults to `http://localhost:8080`)

Env:

```
VITE_API_URL=http://localhost:8000
```

Fetch examples (TypeScript):

```
import { generate, listResults } from "./src/lib/api";
await generate({ prompt: "4-bit adder", width: 4 });
const { runs } = await listResults();
```

You can remove Supabase env keys once all calls use the FastAPI endpoints.

## How can I deploy this project?

Simply open [Lovable](https://lovable.dev/projects/c97769ff-57f2-4a03-877a-f7def091c308) and click on Share -> Publish.

## Can I connect a custom domain to my Lovable project?

Yes, you can!

To connect a domain, navigate to Project > Settings > Domains and click Connect Domain.

Read more here: [Setting up a custom domain](https://docs.lovable.dev/features/custom-domain#custom-domain)
