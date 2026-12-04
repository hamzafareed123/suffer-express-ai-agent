export default function PrivacyPage() {
  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12 sm:px-6 lg:px-8">
      <header>
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-primary">
          Safar Express
        </p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">
          Privacy policy
        </h1>
      </header>

      <div className="mt-8 space-y-8 text-sm leading-7 text-muted">
        <section>
          <h2 className="text-lg font-bold text-foreground">Information we collect</h2>
          <p className="mt-2">
            When you use Safar Express, we may collect your name, phone number,
            email address, booking and trip details, and messages you send to
            our chat assistant.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-foreground">How we use it</h2>
          <p className="mt-2">
            We use this information to process and manage your bookings, provide
            customer support, and send booking confirmations and related
            updates.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-foreground">Payments</h2>
          <p className="mt-2">
            Online payments are handled by Stripe. Your payment is processed
            through Stripe&apos;s checkout service.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-foreground">Sharing and sale of data</h2>
          <p className="mt-2">
            We do not sell your personal information.
          </p>
        </section>

        <section>
          <h2 className="text-lg font-bold text-foreground">Contact</h2>
          <p className="mt-2">
            Questions about this policy? Email{" "}
            <a
              href="mailto:hamzafareed616@gmail.com"
              className="font-semibold text-primary underline underline-offset-2 hover:text-primary-dark"
            >
              hamzafareed616@gmail.com
            </a>
            .
          </p>
        </section>
      </div>
    </main>
  );
}
