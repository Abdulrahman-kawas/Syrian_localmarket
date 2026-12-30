import { lookName, type LookName } from '.';
import { ablaqParts } from './ablaq/parts';
import type { LookParts } from './types';

const all: Record<LookName, LookParts> = { ablaq: ablaqParts };

export const parts: LookParts = all[lookName];
