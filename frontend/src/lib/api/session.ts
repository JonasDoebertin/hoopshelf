import { api } from './client.js';
import { noContentOrFailure } from './failure.js';

/** Signs this browser in; a wrong password fails with `wrong_password`. */
export function signIn(password: string): Promise<void> {
	return noContentOrFailure(api.POST('/api/session', { body: { password } }));
}
