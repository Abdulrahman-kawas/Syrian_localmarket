const { defineConfig } = require('eslint/config');
const expo = require('eslint-config-expo/flat');
const prettier = require('eslint-config-prettier');

// The app runs right-to-left and left-to-right from the same styles, so physical sides are banned.
const PHYSICAL_SIDE = [
  'left',
  'right',
  'marginLeft',
  'marginRight',
  'paddingLeft',
  'paddingRight',
  'borderLeftWidth',
  'borderRightWidth',
  'borderLeftColor',
  'borderRightColor',
  'borderTopLeftRadius',
  'borderTopRightRadius',
  'borderBottomLeftRadius',
  'borderBottomRightRadius',
].join('|');

const BOTH_DIRECTIONS = [
  {
    selector: `CallExpression[callee.object.name="StyleSheet"] Property[key.name=/^(${PHYSICAL_SIDE})$/]`,
    message: 'Use start/end: this breaks in the other writing direction.',
  },
  {
    selector: 'Property[key.name="textAlign"] > Literal[value=/^(left|right)$/]',
    message: 'Use "start" or "end": this breaks in the other writing direction.',
  },
  {
    selector: 'JSXText[value=/[A-Za-z\\u0600-\\u06FF]/]',
    message: 'Put user-facing text in src/i18n/ar.ts and en.ts.',
  },
];

// Everything visual comes from the chosen look (src/looks), so that a new look is a new folder and nothing else.
const LOOK_ONLY = [
  {
    selector: 'Literal[value=/^#([0-9A-Fa-f]{3,4}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$/]',
    message: 'Colours come from useTheme().',
  },
  {
    selector: 'Property[key.name=/^(borderRadius|border(Top|Bottom)(Start|End)Radius|fontSize)$/] > Literal',
    message: 'Take radius and type from @/theme/tokens.',
  },
  {
    selector: 'Property[key.name=/^(fontFamily|fontWeight|boxShadow|shadowColor|elevation)$/] > Literal',
    message: 'Take fonts and elevation from @/theme/tokens.',
  },
];

module.exports = defineConfig([
  {
    ignores: [
      'dist/**',
      '.expo/**',
      'node_modules/**',
      'expo-env.d.ts',
      'design/**',
      'src/map/worker.gen.ts',
    ],
  },
  ...expo,
  prettier,
  {
    files: ['src/**/*.{ts,tsx}'],
    rules: {
      'no-console': 'error',
      eqeqeq: ['error', 'always'],
      '@typescript-eslint/consistent-type-imports': [
        'error',
        { fixStyle: 'inline-type-imports', disallowTypeAnnotations: false },
      ],
      'no-restricted-syntax': ['error', ...BOTH_DIRECTIONS, ...LOOK_ONLY],
      'no-restricted-imports': [
        'error',
        {
          paths: [
            {
              name: 'react-native',
              importNames: ['Text', 'Alert'],
              message: 'Use Txt from @/components/Txt (fonts, scaling, direction).',
            },
          ],
        },
      ],
    },
  },
  {
    files: ['src/looks/**/*.{ts,tsx}'],
    rules: { 'no-restricted-syntax': ['error', ...BOTH_DIRECTIONS] },
  },
  {
    files: ['src/theme/tokens.ts'],
    rules: { 'no-restricted-syntax': 'off' },
  },
  { files: ['jest.setup.js'], languageOptions: { globals: { jest: 'readonly' } } },
  { files: ['src/components/Txt.tsx'], rules: { 'no-restricted-imports': 'off' } },
  { files: ['**/*.test.{ts,tsx}'], rules: { 'no-restricted-syntax': 'off', 'no-restricted-imports': 'off' } },
]);
