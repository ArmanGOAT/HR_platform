// Temporary page for screens that are not built yet; each one is replaced by the real page in its own step.
export default function ComingSoonPage({ title, description }: { title: string; description: string }) {
  return (
    <div className="mx-auto max-w-xl py-16 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-2 text-slate-500 dark:text-slate-400">{description}</p>
      <p className="mt-6 inline-block rounded-full bg-slate-200/70 px-3 py-1 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
        Coming soon
      </p>
    </div>
  );
}
