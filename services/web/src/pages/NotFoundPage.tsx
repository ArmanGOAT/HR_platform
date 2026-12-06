// Shown for any address that no route matches (see App.tsx, path="*").
import { Link } from "react-router";

export default function NotFoundPage() {
  return (
    <div className="mx-auto max-w-xl py-16 text-center">
      <p className="text-sm font-medium text-indigo-600 dark:text-indigo-400">404</p>
      <h1 className="mt-1 text-2xl font-semibold tracking-tight">Page not found</h1>
      <Link to="/" className="mt-6 inline-block text-sm font-medium underline">
        Back to the overview
      </Link>
    </div>
  );
}
