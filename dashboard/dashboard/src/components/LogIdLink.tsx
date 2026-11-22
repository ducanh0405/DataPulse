import Link from 'next/link';

/** A log ID that opens its record in the audit log. The record page itself is built in the log screen. */
export function LogIdLink({ id }: { id: string }) {
  return (
    <Link href={`/log/?id=${encodeURIComponent(id)}`} prefetch={false}>
      {id}
    </Link>
  );
}
