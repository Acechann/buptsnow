import { router } from './router.js';
import { home } from './home.js';
import { creator } from './creator.js';
import { success } from './success.js';
import { gallery } from './gallery.js';
import { ambientSnow } from './snowfall.js';

ambientSnow(document.querySelector('#ambient'));
router(document.querySelector('#view'), {
  '/home': home, '/create': creator, '/success': success, '/gallery': gallery,
});

