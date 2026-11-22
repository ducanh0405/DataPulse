import { Suspense } from 'react';
import '../../styles/alert.css';
import { AlertScreen } from '../../components/alert/AlertScreen';

// The alert id is read from the address (?id=), so the screen waits for the client in a Suspense boundary.
export default function Page() {
  return (
    <Suspense>
      <AlertScreen />
    </Suspense>
  );
}
