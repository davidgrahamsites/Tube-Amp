// The rendering API is a single, versioned dependency shared by both file-based viewers.
export const T=globalThis.RenegadeViewerKit;
if(!T)throw Error('Open the viewer with its evidence folder.');
export const {OrbitControls,RoomEnvironment,toCreasedNormals,GLTFLoader,gunzipSync}=T;
