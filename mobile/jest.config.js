const preset = require('jest-expo/jest-preset');

// @noble ships ES modules only, so Jest has to translate it like the React Native packages.
const [packages, ...others] = preset.transformIgnorePatterns;

module.exports = {
  preset: 'jest-expo',
  setupFiles: [...preset.setupFiles, '<rootDir>/jest.setup.js'],
  moduleNameMapper: { '^@/(.*)$': '<rootDir>/src/$1' },
  testPathIgnorePatterns: ['/node_modules/', '/dist/'],
  transformIgnorePatterns: [packages.replace('(?!(', '(?!(@noble|'), ...others],
};
