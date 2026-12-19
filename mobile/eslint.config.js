// https://docs.expo.dev/guides/using-eslint/
// Expo's rules, plus Prettier formatting reported as lint errors.
// `npm run lint` fails on any warning, matching the backend's ruff + strict mypy.
const { defineConfig, globalIgnores } = require('eslint/config');
const expoConfig = require('eslint-config-expo/flat');
const eslintPluginPrettierRecommended = require('eslint-plugin-prettier/recommended');

module.exports = defineConfig([
  globalIgnores(['dist/*', '.expo/*', 'expo-env.d.ts', 'src/api/schema.d.ts']),
  expoConfig,
  eslintPluginPrettierRecommended,
  {
    rules: {
      // Use a logger that scrubs personal data (day 18), not console output.
      'no-console': ['error', { allow: ['warn', 'error'] }],
      eqeqeq: ['error', 'always'],
      // Tokens go in expo-secure-store, never AsyncStorage (CLAUDE.md).
      'no-restricted-imports': [
        'error',
        {
          paths: [
            {
              name: '@react-native-async-storage/async-storage',
              message: 'Store tokens and personal data with expo-secure-store instead.',
            },
          ],
        },
      ],
    },
  },
]);
