// Types for the API client, all derived from the generated schema.d.ts. Never write an
// API type by hand: change the backend, then regenerate (README, "API types").

import type { components, paths } from './schema';

export type Schemas = components['schemas'];
export type HealthResponse = Schemas['HealthResponse'];
export type MeOut = Schemas['MeOut'];
export type TokenOut = Schemas['TokenOut'];
export type RequestCodeOut = Schemas['RequestCodeOut'];
export type MatchesOut = Schemas['MatchesOut'];
export type ProfileOut = Schemas['ProfileOut'];
export type ProfileUpdate = Schemas['ProfileUpdate'];
export type ProfileTagOut = Schemas['ProfileTagOut'];
export type TagOut = Schemas['TagOut'];
export type ModesOut = Schemas['ModesOut'];
export type MatchOut = Schemas['MatchOut'];
export type SharedTagsOut = Schemas['SharedTagsOut'];

export type Method = 'get' | 'post' | 'patch' | 'delete';

type Operation<P extends keyof paths, M extends Method> = paths[P] extends { [K in M]: infer O }
  ? O
  : never;

/** Paths that have an operation for this method, e.g. PathsFor<'get'> = '/health' | '/me'. */
export type PathsFor<M extends Method> = {
  [P in keyof paths]: paths[P] extends { [K in M]: object } ? P : never;
}[keyof paths];

type JsonContent<R> = R extends { content: { 'application/json': infer J } } ? J : never;

type SuccessBody<O> = O extends { responses: infer R }
  ? | { [S in keyof R]: S extends 200 | 201 | 202 ? JsonContent<R[S]> : never }[keyof R]
    | (204 extends keyof R ? undefined : never)
  : never;

/** What a successful call returns: the JSON body, or undefined for 204 No Content. */
export type ResponseOf<P extends keyof paths, M extends Method> = SuccessBody<Operation<P, M>>;

/** The JSON request body, or undefined when the operation takes none. */
export type BodyOf<P extends keyof paths, M extends Method> =
  Operation<P, M> extends { requestBody: { content: { 'application/json': infer B } } }
    ? B
    : undefined;
