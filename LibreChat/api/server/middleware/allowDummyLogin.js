const bcrypt = require('bcryptjs');
const { logger } = require('@librechat/data-schemas');
const { SystemRoles } = require('librechat-data-provider');
const { isEnabled } = require('@librechat/api');
const { findUser, createUser, updateUser } = require('~/models');

const DEFAULT_DUMMY_EMAIL = 'dummy@example.com';
const DEFAULT_DUMMY_PASSWORD = 'dummy-password';
const DUMMY_EMAIL_ALIASES = new Set(['dummy@exmaple.com']);

const allowDummyLogin = async (req, _res, next) => {
  if (!isEnabled(process.env.ALLOW_DUMMY_LOGIN)) {
    return next();
  }

  const dummyEmail = (process.env.DUMMY_LOGIN_EMAIL || DEFAULT_DUMMY_EMAIL).trim().toLowerCase();
  const dummyPassword = process.env.DUMMY_LOGIN_PASSWORD || DEFAULT_DUMMY_PASSWORD;
  const email = req.body?.email?.trim().toLowerCase();
  const password = req.body?.password;

  const isDummyEmail = email === dummyEmail || DUMMY_EMAIL_ALIASES.has(email);

  if (!isDummyEmail || password !== dummyPassword) {
    return next();
  }

  try {
    let user = await findUser({ email: dummyEmail }, '+password');

    if (!user) {
      const salt = bcrypt.genSaltSync(10);
      const newUser = await createUser(
        {
          provider: 'local',
          email: dummyEmail,
          username: 'dummy',
          name: 'Dummy User',
          avatar: null,
          role: SystemRoles.USER,
          password: bcrypt.hashSync(dummyPassword, salt),
          emailVerified: true,
        },
        undefined,
        true,
        true,
      );
      user = await findUser({ _id: newUser._id }, '+password');
    } else if (!user.emailVerified) {
      await updateUser(user._id, { emailVerified: true });
      user.emailVerified = true;
    }

    logger.info(`[Dummy Login] [Login successful] [Username: ${dummyEmail}] [Request-IP: ${req.ip}]`);
    req.user = user;
    return next();
  } catch (err) {
    logger.error('[allowDummyLogin] Error while preparing dummy user:', err);
    return next(err);
  }
};

module.exports = allowDummyLogin;
