const face = document.getElementById('interactive-face');

// A list of all possible expressions, used to clean up classes
const expressions = ['neutral', 'happy', 'surprised', 'sad', 'cool', 'skeptical'];

/**
 * Sets the face to a new expression.
 * @param {string} newExpression - The name of the expression class to apply.
 */
function setExpression(newExpression) {
    // First, remove any of the old expression classes
    face.classList.remove(...expressions);
    
    // Then, add the new one that was clicked
    face.classList.add(newExpression);
}