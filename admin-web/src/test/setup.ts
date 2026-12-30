import { cleanup } from '@testing-library/react';
import { afterEach, beforeEach } from 'vitest';
import { dropTokens } from '../api/client';

// jsdom knows <dialog> but not how to open it as a modal.
if (!('showModal' in HTMLDialogElement.prototype)) {
  Object.assign(HTMLDialogElement.prototype, {
    showModal(this: HTMLDialogElement) {
      this.open = true;
    },
    close(this: HTMLDialogElement) {
      this.open = false;
    },
  });
}

beforeEach(() => {
  dropTokens();
  localStorage.clear();
  sessionStorage.clear();
});
afterEach(cleanup);
