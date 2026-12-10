// Temporary page for screens that are not built yet; each one is replaced by the real page in its own step.
export default function ComingSoonPage({ title, description }: { title: string; description: string }) {
  return (
    <div className="mx-auto max-w-xl py-16 text-center">
      <h1 className="text-2xl font-medium tracking-tight">{title}</h1>
      <p className="mt-2 text-muted dark:text-muted/70">{description}</p>
      <p className="mt-6 inline-block rounded-full bg-line px-3 py-1 text-xs font-medium text-ink/80 dark:bg-slate-800 dark:text-slate-300">
        Coming soon
      </p>
    </div>
  );
}
